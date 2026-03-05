"""
OpenAI-compatible tool function definitions for the Sales Agent.
Each tool is defined as a JSON schema for function calling and
has a corresponding execution function.
"""

import json
from datetime import datetime
from typing import Any
from services import supabase_service, calendar_service, calendly_service, slack_service
from utils.logger import get_logger

logger = get_logger("agent_tools")


# ═══════════════════════════════════════════════════════════
# TOOL SCHEMAS — passed to OpenAI chat.completions.create()
# ═══════════════════════════════════════════════════════════

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "fetch_vehicle_details",
            "description": "Retrieve detailed information about a specific truck from inventory. Use this when the customer asks about a truck or you need vehicle specs to present.",
            "parameters": {
                "type": "object",
                "properties": {
                    "vehicle_name": {
                        "type": "string",
                        "description": "Name or partial name of the truck (e.g., 'Trail Blazer', 'Mountain King', 'Desert Storm', 'Thunder Ridge')"
                    }
                },
                "required": ["vehicle_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_all_vehicles",
            "description": "Get a summary list of all available trucks in inventory. Use when the customer wants to know what's available.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "qualify_lead",
            "description": "Save or update lead qualification data. Call this after gathering customer intent, timeline, and budget information.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caller_id": {
                        "type": "string",
                        "description": "Customer's phone number or caller identifier"
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Customer's first name"
                    },
                    "vehicle_name": {
                        "type": "string",
                        "description": "Name of the truck they're interested in"
                    },
                    "intent": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "very_high"],
                        "description": "Customer's buying intent level"
                    },
                    "notes": {
                        "type": "string",
                        "description": "Additional notes about the customer (use case, timeline, etc.)"
                    }
                },
                "required": ["caller_id", "customer_name", "intent"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_calendar_availability",
            "description": "Check available test drive time slots for a specific date. Only call this after the truck is identified and the customer is interested in booking.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Date to check availability for, in YYYY-MM-DD format"
                    }
                },
                "required": ["date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "book_test_drive",
            "description": "Book a confirmed test drive appointment. Only call after availability is checked and the customer has selected a slot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caller_id": {
                        "type": "string",
                        "description": "Customer's phone number"
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Customer's name"
                    },
                    "vehicle_name": {
                        "type": "string",
                        "description": "Name of the truck for the test drive"
                    },
                    "slot_start": {
                        "type": "string",
                        "description": "Selected slot start time (ISO format)"
                    },
                    "slot_end": {
                        "type": "string",
                        "description": "Selected slot end time (ISO format)"
                    },
                    "customer_email": {
                        "type": "string",
                        "description": "Customer email (optional)"
                    }
                },
                "required": ["caller_id", "customer_name", "vehicle_name", "slot_start", "slot_end"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "save_call_summary",
            "description": "Save the call transcript and a brief summary after the call ends or before wrapping up.",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_id": {
                        "type": "string",
                        "description": "Unique call identifier"
                    },
                    "summary": {
                        "type": "string",
                        "description": "Brief summary of the call outcome"
                    },
                    "transcript": {
                        "type": "string",
                        "description": "Full or partial transcript of the conversation"
                    }
                },
                "required": ["call_id", "summary"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "notify_sales_team",
            "description": "Send a notification to the dealership sales team via Slack. Use for new bookings, hot leads, or escalations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "message_type": {
                        "type": "string",
                        "enum": ["new_booking", "hot_lead", "escalation", "missed_call"],
                        "description": "Type of notification"
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Customer name"
                    },
                    "vehicle_name": {
                        "type": "string",
                        "description": "Vehicle of interest"
                    },
                    "slot": {
                        "type": "string",
                        "description": "Booking slot (for new_booking type)"
                    },
                    "phone": {
                        "type": "string",
                        "description": "Customer phone number"
                    },
                    "intent": {
                        "type": "string",
                        "description": "Intent level (for hot_lead type)"
                    },
                    "reason": {
                        "type": "string",
                        "description": "Escalation reason (for escalation type)"
                    },
                    "notes": {
                        "type": "string",
                        "description": "Additional notes"
                    }
                },
                "required": ["message_type"]
            }
        }
    },
]


# ═══════════════════════════════════════════════════════════
# TOOL EXECUTION FUNCTIONS
# ═══════════════════════════════════════════════════════════

async def execute_tool(name: str, arguments: dict) -> str:
    """
    Dispatch a tool call to the appropriate service function.
    Returns a JSON string result for injection back into the conversation.
    """
    logger.info(f"Executing tool: {name}", extra={"metadata": arguments})

    try:
        if name == "fetch_vehicle_details":
            return await _fetch_vehicle_details(arguments)
        elif name == "list_all_vehicles":
            return await _list_all_vehicles(arguments)
        elif name == "qualify_lead":
            return await _qualify_lead(arguments)
        elif name == "check_calendar_availability":
            return await _check_calendar_availability(arguments)
        elif name == "book_test_drive":
            return await _book_test_drive(arguments)
        elif name == "save_call_summary":
            return await _save_call_summary(arguments)
        elif name == "notify_sales_team":
            return await _notify_sales_team(arguments)
        else:
            return json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as e:
        logger.error(f"Tool execution error [{name}]: {e}")
        return json.dumps({"error": str(e)})


# ── Individual tool implementations ──

async def _fetch_vehicle_details(args: dict) -> str:
    vehicle_name = args.get("vehicle_name", "")
    truck = supabase_service.get_truck_by_name(vehicle_name)
    if truck:
        return json.dumps(truck)
    return json.dumps({"error": f"No truck found matching '{vehicle_name}'. Available trucks: Trail Blazer X1, Mountain King Pro, Desert Storm GT, Thunder Ridge SR"})


async def _list_all_vehicles(args: dict) -> str:
    trucks = supabase_service.get_all_trucks()
    summary = []
    for t in trucks:
        summary.append({
            "name": t.get("name", "Unknown"),
            "price": f"${t.get('price', 0):,.0f}",
            "engine": t.get("engine", "Unknown"),
            "highlight": t.get("modifications", t.get("features", [""])[0] if t.get("features") else ""),
        })
    return json.dumps(summary)


async def _qualify_lead(args: dict) -> str:
    lead_data = {
        "caller_id": args.get("caller_id", "unknown"),
        "customer_name": args.get("customer_name", ""),
        "vehicle_name": args.get("vehicle_name", ""),
        "intent": args.get("intent", "low"),
        "qualification_status": "qualified" if args.get("intent") in ("high", "very_high") else "qualifying",
        "notes": args.get("notes", ""),
        "updated_at": datetime.now().isoformat(),
    }
    result = supabase_service.upsert_lead(lead_data)
    return json.dumps({"status": "lead_saved", "qualification": lead_data["qualification_status"], "data": result})


async def _check_calendar_availability(args: dict) -> str:
    date_str = args.get("date", "")
    if not date_str:
        # Default to tomorrow
        from datetime import timedelta
        date_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    slots = calendar_service.get_available_slots(date_str)
    return json.dumps({
        "date": date_str,
        "available_slots": slots,
        "total_available": len(slots),
    })


async def _book_test_drive(args: dict) -> str:
    customer_name = args.get("customer_name", "Customer")
    vehicle_name = args.get("vehicle_name", "")
    slot_start = args.get("slot_start", "")
    slot_end = args.get("slot_end", "")
    caller_id = args.get("caller_id", "")

    booking = await calendly_service.create_booking(
        name=customer_name,
        email=args.get("customer_email"),
        slot_start=slot_start,
        slot_end=slot_end,
        vehicle_name=vehicle_name,
        phone=caller_id,
    )

    # Save booking to Supabase
    supabase_service.save_booking({
        "caller_id": caller_id,
        "customer_name": customer_name,
        "vehicle_name": vehicle_name,
        "slot": slot_start,
        "confirmed": True,
        "event_id": booking.get("event_id", ""),
        "source": booking.get("source", ""),
        "booking_url": booking.get("booking_url", ""),
        "created_at": datetime.now().isoformat(),
    })

    # ── Automatically notify Slack on every confirmed booking ──
    # This is guaranteed — does NOT depend on LLM calling notify_sales_team
    try:
        # Format slot for display
        slot_display = slot_start
        try:
            from datetime import datetime as dt
            parsed = dt.fromisoformat(slot_start)
            slot_display = parsed.strftime("%B %d, %Y at %I:%M %p")
        except Exception:
            pass

        await slack_service.send_notification("new_booking", {
            "customer_name": customer_name,
            "vehicle_name": vehicle_name,
            "slot": slot_display,
            "phone": caller_id,
            "booking_url": booking.get("booking_url", ""),
            "calendar_event_id": booking.get("event_id", ""),
            "source": booking.get("source", "demo"),
        })
        logger.info(f"Slack new_booking notification sent for {customer_name}")
    except Exception as e:
        logger.error(f"Auto Slack notification failed (booking still confirmed): {e}")

    # ── Return CLEAN result to LLM — do NOT expose booking_url ──
    # We intentionally hide the Calendly URL from Amy to prevent her from
    # telling the customer to "go book via Calendly themselves".
    # The booking is already DONE via Google Calendar. Slack has been notified.
    try:
        slot_display = slot_start
        from datetime import datetime as dt
        parsed = dt.fromisoformat(slot_start)
        slot_display = parsed.strftime("%A, %B %d, %Y at %I:%M %p")
    except Exception:
        slot_display = slot_start

    return json.dumps({
        "status": "booked",
        "confirmed": True,
        "customer_name": customer_name,
        "vehicle": vehicle_name,
        "appointment": slot_display,
        "message": (
            f"Test drive for {customer_name} in the {vehicle_name} is CONFIRMED for {slot_display}. "
            f"The appointment is saved in our calendar. Tell the customer they are all set!"
        ),
    })


async def _save_call_summary(args: dict) -> str:
    call_data = {
        "call_id": args.get("call_id", ""),
        "summary": args.get("summary", ""),
        "transcript": args.get("transcript", ""),
        "saved_at": datetime.now().isoformat(),
    }
    result = supabase_service.save_call_log(call_data)
    return json.dumps({"status": "saved", "call_id": call_data["call_id"]})


async def _notify_sales_team(args: dict) -> str:
    message_type = args.get("message_type", "hot_lead")
    details = {
        "customer_name": args.get("customer_name", "N/A"),
        "vehicle_name": args.get("vehicle_name", "N/A"),
        "slot": args.get("slot", ""),
        "phone": args.get("phone", ""),
        "intent": args.get("intent", ""),
        "reason": args.get("reason", ""),
        "notes": args.get("notes", ""),
        "caller_id": args.get("phone", ""),
    }
    success = await slack_service.send_notification(message_type, details)
    return json.dumps({"status": "sent" if success else "logged", "type": message_type})
