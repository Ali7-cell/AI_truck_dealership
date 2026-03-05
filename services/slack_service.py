"""
Slack notification service — sends formatted alerts via incoming webhook.
"""

import httpx
from typing import Optional
from utils.logger import get_logger
from config import settings

logger = get_logger("slack_service")


async def send_notification(message_type: str, details: dict) -> bool:
    """
    Send a formatted Slack notification via webhook.

    Args:
        message_type: One of "new_booking", "hot_lead", "escalation", "missed_call"
        details: Dict with context-specific data

    Returns:
        True if notification sent successfully.
    """
    if not settings.slack_webhook_url:
        logger.warning(f"Slack not configured — notification logged: [{message_type}] {details}")
        return False

    payload = _format_message(message_type, details)

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                settings.slack_webhook_url,
                json=payload,
                timeout=10.0,
            )
            if response.status_code == 200:
                logger.info(f"Slack notification sent: {message_type}")
                return True
            else:
                logger.error(f"Slack webhook failed ({response.status_code}): {response.text}")
                return False
    except Exception as e:
        logger.error(f"Slack notification error: {e}")
        return False


def _format_message(message_type: str, details: dict) -> dict:
    """Format a Slack Block Kit message based on notification type."""

    if message_type == "new_booking":
        booking_url = details.get("booking_url", "")
        cal_event_id = details.get("calendar_event_id", "")
        source = details.get("source", "system")

        # Build extra info block
        extra_fields = []
        if booking_url:
            extra_fields.append({"type": "mrkdwn", "text": f"*Calendly Link:*\n<{booking_url}|Book / Confirm via Calendly>"})
        if cal_event_id:
            extra_fields.append({"type": "mrkdwn", "text": f"*Calendar Event:*\n`{cal_event_id}`"})
        extra_fields.append({"type": "mrkdwn", "text": f"*Source:*\n{source}"})

        blocks = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "🚗 New Test Drive Booked!", "emoji": True}
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Customer:*\n{details.get('customer_name', 'N/A')}"},
                    {"type": "mrkdwn", "text": f"*Vehicle:*\n{details.get('vehicle_name', 'N/A')}"},
                    {"type": "mrkdwn", "text": f"*Date/Time:*\n{details.get('slot', 'N/A')}"},
                    {"type": "mrkdwn", "text": f"*Phone:*\n{details.get('phone', 'N/A')}"},
                ]
            },
        ]

        if extra_fields:
            blocks.append({"type": "section", "fields": extra_fields})

        blocks += [
            {"type": "divider"},
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": "📞 Booked via AI Sales Agent • Thunder Road Off-Road Trucks"}
                ]
            }
        ]
        return {"blocks": blocks}

    elif message_type == "hot_lead":
        return {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "🔥 Hot Lead Detected!", "emoji": True}
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Customer:*\n{details.get('customer_name', 'N/A')}"},
                        {"type": "mrkdwn", "text": f"*Vehicle Interest:*\n{details.get('vehicle_name', 'N/A')}"},
                        {"type": "mrkdwn", "text": f"*Intent Level:*\n{details.get('intent', 'N/A')}"},
                        {"type": "mrkdwn", "text": f"*Phone:*\n{details.get('phone', 'N/A')}"},
                    ]
                },
                {
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn", "text": f"💡 Notes: {details.get('notes', 'No additional notes')}"}
                    ]
                }
            ]
        }

    elif message_type == "escalation":
        return {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "⚠️ Call Escalation Required", "emoji": True}
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Caller:*\n{details.get('caller_id', 'N/A')}"},
                        {"type": "mrkdwn", "text": f"*Reason:*\n{details.get('reason', 'Customer requested human agent')}"},
                    ]
                },
                {
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn", "text": "🚨 Immediate attention required"}
                    ]
                }
            ]
        }

    elif message_type == "missed_call":
        return {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "📵 Missed / Dropped Call", "emoji": True}
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Caller:*\n{details.get('caller_id', 'N/A')}"},
                        {"type": "mrkdwn", "text": f"*Duration:*\n{details.get('duration', 'N/A')} seconds"},
                    ]
                }
            ]
        }

    else:
        return {
            "text": f"[{message_type}] {details}"
        }
