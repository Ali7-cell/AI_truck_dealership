"""
Google Calendar service — checks dealership availability for test drive slots
and creates confirmed booking events.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from utils.logger import get_logger
from config import settings

logger = get_logger("calendar_service")

# Pakistan Standard Time offset: UTC+5
PKT = timezone(timedelta(hours=5))

# ── Google Calendar Client ──
_service = None


def _get_calendar_service():
    """Initialize the Google Calendar API service (lazy)."""
    global _service
    if _service is not None:
        return _service

    try:
        import os
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        SCOPES = [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ]
        creds = None
        token_path = "token.json"
        creds_path = settings.google_credentials_path

        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            elif os.path.exists(creds_path):
                flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
                creds = flow.run_local_server(port=0)
            else:
                logger.warning("Google Calendar credentials not found — using demo slots")
                return None

            with open(token_path, "w") as token:
                token.write(creds.to_json())

        _service = build("calendar", "v3", credentials=creds)
        logger.info("Google Calendar service initialized successfully")
        return _service

    except Exception as e:
        logger.error(f"Google Calendar init failed: {e}")
        return None


def _to_rfc3339(dt: datetime) -> str:
    """Convert a datetime to RFC3339 format required by Google Calendar API."""
    # If the datetime has no tzinfo, assume PKT
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PKT)
    return dt.isoformat()


def get_available_slots(
    date_str: str,
    duration_minutes: int = 60,
    business_start: int = 9,
    business_end: int = 17,
) -> List[dict]:
    """
    Check Google Calendar for available time slots on a given date.

    Args:
        date_str: Date string in YYYY-MM-DD format
        duration_minutes: Slot duration in minutes (default 60)
        business_start: Start of business hours (24h, default 9)
        business_end: End of business hours (24h, default 17)

    Returns:
        List of available slot dicts: [{"start": "...", "end": "...", "display": "..."}]
    """
    service = _get_calendar_service()

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        logger.error(f"Invalid date format: {date_str}")
        return _generate_demo_slots(date_str)

    if service:
        try:
            # Define PKT business hour boundaries as RFC3339
            time_min_dt = target_date.replace(hour=business_start, minute=0, tzinfo=PKT)
            time_max_dt = target_date.replace(hour=business_end, minute=0, tzinfo=PKT)
            time_min = _to_rfc3339(time_min_dt)
            time_max = _to_rfc3339(time_max_dt)

            # Query freebusy
            body = {
                "timeMin": time_min,
                "timeMax": time_max,
                "items": [{"id": settings.google_calendar_id}],
                "timeZone": "Asia/Karachi",
            }
            result = service.freebusy().query(body=body).execute()
            busy_slots = result["calendars"][settings.google_calendar_id]["busy"]

            # Generate all possible slots
            all_slots = []
            current = target_date.replace(hour=business_start, minute=0, tzinfo=PKT)
            end_time = target_date.replace(hour=business_end, minute=0, tzinfo=PKT)

            while current + timedelta(minutes=duration_minutes) <= end_time:
                slot_end = current + timedelta(minutes=duration_minutes)
                all_slots.append((current, slot_end))
                current += timedelta(minutes=duration_minutes)

            # Filter out busy slots
            available = []
            for slot_start, slot_end in all_slots:
                is_busy = False
                for busy in busy_slots:
                    busy_start = datetime.fromisoformat(busy["start"])
                    busy_end = datetime.fromisoformat(busy["end"])
                    # Make timezone-aware for comparison
                    if busy_start.tzinfo is None:
                        busy_start = busy_start.replace(tzinfo=PKT)
                    if busy_end.tzinfo is None:
                        busy_end = busy_end.replace(tzinfo=PKT)
                    if slot_start < busy_end and slot_end > busy_start:
                        is_busy = True
                        break
                if not is_busy:
                    available.append({
                        "start": _to_rfc3339(slot_start),
                        "end": _to_rfc3339(slot_end),
                        "display": f"{slot_start.strftime('%I:%M %p')} - {slot_end.strftime('%I:%M %p')} PKT",
                    })

            logger.info(f"Found {len(available)} available slots for {date_str} via Google Calendar")
            return available

        except Exception as e:
            logger.error(f"Google Calendar freebusy query failed: {e}")

    # Fallback: demo slots
    return _generate_demo_slots(date_str)


def create_calendar_event(
    summary: str,
    start_time: str,
    end_time: str,
    description: str = "",
    attendee_email: Optional[str] = None,
) -> Optional[dict]:
    """Create a Google Calendar event for a test drive booking."""
    service = _get_calendar_service()

    # Normalize datetimes to RFC3339 format with PKT timezone
    try:
        start_dt = datetime.fromisoformat(start_time)
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=PKT)
        start_rfc = _to_rfc3339(start_dt)
    except Exception:
        start_rfc = start_time  # use as-is if already formatted

    try:
        end_dt = datetime.fromisoformat(end_time)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=PKT)
        end_rfc = _to_rfc3339(end_dt)
    except Exception:
        end_rfc = end_time

    if not service:
        logger.info(f"Calendar event created (demo mode): {summary} at {start_rfc}")
        return {
            "id": f"demo_event_{datetime.now().timestamp():.0f}",
            "summary": summary,
            "start": start_rfc,
            "end": end_rfc,
            "status": "confirmed",
        }

    try:
        event_body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start_rfc, "timeZone": "Asia/Karachi"},
            "end": {"dateTime": end_rfc, "timeZone": "Asia/Karachi"},
        }

        if attendee_email:
            event_body["attendees"] = [{"email": attendee_email}]

        event = service.events().insert(
            calendarId=settings.google_calendar_id,
            body=event_body,
            sendUpdates="all" if attendee_email else "none",
        ).execute()

        logger.info(
            f"Google Calendar event created: {event.get('id')} | "
            f"Summary: {summary} | Start: {start_rfc}"
        )
        return event

    except Exception as e:
        logger.error(f"Google Calendar event creation failed: {e}")
        # Return a demo confirmation so the booking flow doesn't break
        return {
            "id": f"demo_event_{datetime.now().timestamp():.0f}",
            "summary": summary,
            "start": start_rfc,
            "end": end_rfc,
            "status": "confirmed_offline",
        }


def _generate_demo_slots(date_str: str) -> List[dict]:
    """Generate demo availability slots when Google Calendar is not configured."""
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d")
        target_date = target_date.replace(tzinfo=PKT)
    except ValueError:
        target_date = (datetime.now(tz=PKT) + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    slots = []
    for hour in [9, 10, 11, 13, 14, 15, 16]:
        start = target_date.replace(hour=hour, minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=1)
        slots.append({
            "start": _to_rfc3339(start),
            "end": _to_rfc3339(end),
            "display": f"{start.strftime('%I:%M %p')} - {end.strftime('%I:%M %p')} PKT",
        })

    logger.info(f"Generated {len(slots)} demo slots for {date_str}")
    return slots
