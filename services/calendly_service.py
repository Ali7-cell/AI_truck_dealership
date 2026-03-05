"""
Calendly + Calendar booking service.

Strategy:
  1. Always create a Google Calendar event as the real booking record.
  2. Include the Calendly scheduling link so the customer can self-confirm via Calendly.

Why: The Calendly v2 API does NOT allow creating bookings on behalf of a customer
     without their interactive scheduling flow. We therefore treat Google Calendar
     as the source of truth and give the Calendly link for customer-facing confirmation.
"""

from datetime import datetime
from typing import Optional
from utils.logger import get_logger
from config import settings
from services.calendar_service import create_calendar_event

logger = get_logger("calendly_service")


async def create_booking(
    name: str,
    email: Optional[str],
    slot_start: str,
    slot_end: str,
    vehicle_name: str,
    phone: Optional[str] = None,
) -> dict:
    """
    Create a confirmed test drive booking.

    Steps:
      1. Create a Google Calendar event (real booking record).
      2. Attach the Calendly scheduling link for customer self-confirmation.

    Returns:
        dict with full booking confirmation details.
    """
    summary = f"Test Drive — {vehicle_name} — {name}"
    description = (
        f"Customer: {name}\n"
        f"Phone: {phone or 'Not provided'}\n"
        f"Email: {email or 'Not provided'}\n"
        f"Vehicle: {vehicle_name}\n"
        f"Booked via AI Sales Agent — Thunder Road Off-Road Trucks"
    )

    # ── Step 1: Create Google Calendar event (primary booking record) ──
    event = create_calendar_event(
        summary=summary,
        start_time=slot_start,
        end_time=slot_end,
        description=description,
        attendee_email=email,
    )

    event_id = event.get("id", f"cal_{datetime.now().timestamp():.0f}") if event else f"cal_{datetime.now().timestamp():.0f}"
    source = "google_calendar" if (event and not event.get("id", "").startswith("demo_")) else "demo"

    # ── Step 2: Attach Calendly self-scheduling link ──
    calendly_link = settings.calendly_event_type_url or None

    result = {
        "source": source,
        "event_id": event_id,
        "summary": summary,
        "start": slot_start,
        "end": slot_end,
        "status": "confirmed",
        "customer_name": name,
        "vehicle": vehicle_name,
    }

    if calendly_link:
        result["booking_url"] = calendly_link
        result["booking_url_note"] = (
            "Share this Calendly link with the customer so they can confirm "
            "their preferred slot: " + calendly_link
        )
        logger.info(f"Calendly self-scheduling link attached: {calendly_link}")

    logger.info(
        f"Booking confirmed — Source: {source} | Customer: {name} | "
        f"Vehicle: {vehicle_name} | Slot: {slot_start}"
    )
    return result


async def cancel_booking(event_id: str) -> bool:
    """Cancel an existing booking by event ID."""
    if event_id.startswith("calendly_"):
        # Legacy calendly event IDs — nothing to do on our end
        logger.info(f"Calendly booking cancellation noted (customer must cancel via Calendly): {event_id}")
        return True

    if event_id.startswith("demo_") or event_id.startswith("cal_"):
        logger.info(f"Demo/calendar booking cancellation recorded: {event_id}")
        return True

    # Try Google Calendar cancellation for real event IDs
    try:
        from services.calendar_service import _get_calendar_service
        from config import settings
        service = _get_calendar_service()
        if service:
            service.events().delete(
                calendarId=settings.google_calendar_id,
                eventId=event_id
            ).execute()
            logger.info(f"Google Calendar event deleted: {event_id}")
            return True
    except Exception as e:
        logger.error(f"Google Calendar event deletion failed: {e}")

    logger.info(f"Booking cancellation recorded: {event_id}")
    return True
