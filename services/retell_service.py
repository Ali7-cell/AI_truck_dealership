"""
Retell voice service — handles WebSocket LLM integration and call lifecycle events.
Implements Retell's Custom LLM WebSocket protocol.
"""

import json
from typing import Optional
from utils.logger import get_logger
from agent.sales_agent import get_agent

logger = get_logger("retell_service")


async def handle_retell_llm_websocket(websocket):
    """
    Handle a Retell Custom LLM WebSocket connection.
    
    Protocol:
    1. Retell connects and sends a "call_details" event
    2. For each user utterance, Retell sends "response_required" or "reminder"
    3. We process through the agent and stream back the response
    4. Connection closes when the call ends
    """
    agent = get_agent()
    call_id = None
    caller_id = None
    response_id = 0

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                logger.error(f"Invalid JSON from Retell: {message[:100]}")
                continue

            interaction_type = data.get("interaction_type", "")

            # ── Call Details (initial connection) ──
            if interaction_type == "call_details":
                call_id = data.get("call", {}).get("call_id", "unknown")
                caller_id = data.get("call", {}).get("from_number", None)
                logger.info(
                    f"Retell call started: {call_id}",
                    extra={"call_id": call_id, "caller_id": caller_id}
                )

                # Generate greeting
                greeting = await agent.get_greeting(call_id, caller_id)
                response_id += 1
                await websocket.send_text(json.dumps({
                    "response_id": response_id,
                    "content": greeting,
                    "content_complete": True,
                    "end_call": False,
                }))

            # ── Response Required (user spoke, agent must reply) ──
            elif interaction_type == "response_required":
                transcript = data.get("transcript", [])
                if not call_id:
                    call_id = data.get("call_id", "unknown")

                # Extract the latest user utterance
                user_text = _extract_latest_user_text(transcript)
                if not user_text:
                    continue

                logger.info(
                    f"User said: {user_text[:100]}",
                    extra={"call_id": call_id}
                )

                # Process through agent
                agent_response = await agent.process_message(
                    call_id=call_id,
                    user_message=user_text,
                    caller_id=caller_id,
                )

                # Check if agent wants to end the call
                end_call = _should_end_call(agent_response)

                response_id += 1
                await websocket.send_text(json.dumps({
                    "response_id": response_id,
                    "content": agent_response,
                    "content_complete": True,
                    "end_call": end_call,
                }))

            # ── Reminder (agent should re-engage) ──
            elif interaction_type == "reminder":
                if not call_id:
                    continue

                agent_response = await agent.process_message(
                    call_id=call_id,
                    user_message="[SYSTEM: The customer has been silent. Gently re-engage them.]",
                    caller_id=caller_id,
                )

                response_id += 1
                await websocket.send_text(json.dumps({
                    "response_id": response_id,
                    "content": agent_response,
                    "content_complete": True,
                    "end_call": False,
                }))

            # ── Update Only (transcript update, no response needed) ──
            elif interaction_type == "update_only":
                # Just log, no response needed
                logger.info(
                    f"Transcript update for call {call_id}",
                    extra={"call_id": call_id}
                )

            # ── Ping ──
            elif interaction_type == "ping":
                await websocket.send_text(json.dumps({"response_type": "pong"}))

    except Exception as e:
        logger.error(f"WebSocket error for call {call_id}: {e}")
    finally:
        # Clean up session
        if call_id:
            state = agent.end_session(call_id)
            if state:
                # Save call summary
                from agent.tools import execute_tool
                transcript_text = _format_transcript(state.conversation_history)
                await execute_tool("save_call_summary", {
                    "call_id": call_id,
                    "summary": f"Call with {state.customer_name or 'unknown customer'}. "
                               f"Vehicle: {state.vehicle_name or 'not identified'}. "
                               f"Intent: {state.intent.value}. "
                               f"Booking: {state.booking_status.value}.",
                    "transcript": transcript_text,
                })
            logger.info(f"Retell call ended: {call_id}", extra={"call_id": call_id})


async def handle_retell_http_webhook(payload: dict) -> str:
    """
    Handle a Retell HTTP POST webhook.
    Receives current transcript/text, processes through agent, returns response.
    """
    logger.info(f"Incoming HTTP Webhook Payload: {json.dumps(payload)}")

    agent = get_agent()

    # Extract call_id — MUST be unique per call to maintain separate sessions
    call_id = (
        payload.get("call_id")
        or payload.get("callId")
        or (payload.get("call") or {}).get("call_id")
        or "http_call_001"
    )

    # Extract caller phone from all possible fields Retell sends
    caller_id = (
        payload.get("from_number")
        or payload.get("fromNumber")
        or (payload.get("call") or {}).get("from_number")
        or payload.get("caller_id")
        or None
    )

    # Extract user's latest message
    user_text = payload.get("text", "") or payload.get("content", "")
    if not user_text and "transcript" in payload:
        user_text = _extract_latest_user_text(payload.get("transcript", []))

    # If no user text yet, this is the initial connection — send greeting
    if not user_text:
        state = agent.get_session(call_id)
        if not state:
            greeting = await agent.get_greeting(call_id, caller_id)
            return greeting
        return "How can I help you?"

    # Process through agent (maintains conversation history per call_id)
    agent_response = await agent.process_message(
        call_id=call_id,
        user_message=user_text,
        caller_id=caller_id,
    )

    return agent_response


async def handle_call_event(event_type: str, payload: dict):
    """
    Handle Retell call lifecycle webhook events (HTTP, not WebSocket).

    Events:
    - call_started: A new call has started
    - call_ended: A call has ended
    - call_analyzed: Post-call analysis ready
    """
    call_id = payload.get("call_id", "unknown")

    if event_type == "call_started":
        logger.info(f"Call started event: {call_id}", extra={"call_id": call_id, "event_type": "call_started"})

    elif event_type == "call_ended":
        logger.info(f"Call ended event: {call_id}", extra={"call_id": call_id, "event_type": "call_ended"})
        duration = payload.get("duration_ms", 0) / 1000
        disconnection = payload.get("disconnection_reason", "unknown")

        # Notify if it was a short/missed call
        if duration < 10:
            from services.slack_service import send_notification
            await send_notification("missed_call", {
                "caller_id": payload.get("from_number", "unknown"),
                "duration": int(duration),
            })

    elif event_type == "call_analyzed":
        logger.info(f"Call analysis ready: {call_id}", extra={"call_id": call_id, "event_type": "call_analyzed"})


def _extract_latest_user_text(transcript: list) -> Optional[str]:
    """Extract the most recent user utterance from Retell transcript format."""
    if not transcript:
        return None
    # Retell transcript is a list of {role, content} entries
    for entry in reversed(transcript):
        if entry.get("role") == "user":
            return entry.get("content", "").strip()
    return None


def _should_end_call(response: str) -> bool:
    """Check if the agent's response indicates the call should end."""
    end_phrases = [
        "have a great day",
        "drive safe",
        "see you then",
        "goodbye",
        "take care",
        "talk soon",
    ]
    response_lower = response.lower()
    return any(phrase in response_lower for phrase in end_phrases)


def _format_transcript(conversation_history: list) -> str:
    """Format conversation history into a readable transcript."""
    lines = []
    for msg in conversation_history:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "system":
            continue
        elif role == "user":
            lines.append(f"Customer: {content}")
        elif role == "assistant" and content:
            lines.append(f"Agent: {content}")
        elif role == "tool":
            lines.append(f"[Tool Result]: {content[:200]}...")
    return "\n".join(lines)
