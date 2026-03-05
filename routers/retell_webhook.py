"""
Retell webhook routes — WebSocket for Custom LLM and HTTP for call events.
"""

from fastapi import APIRouter, WebSocket, Request, HTTPException
from fastapi.responses import JSONResponse
from services.retell_service import handle_retell_llm_websocket, handle_call_event
from utils.logger import get_logger

logger = get_logger("retell_webhook")
router = APIRouter(prefix="/webhook/retell", tags=["Retell"])


@router.websocket("/llm-websocket/{call_id}")
async def retell_llm_websocket(websocket: WebSocket, call_id: str):
    """
    WebSocket endpoint for Retell Custom LLM integration.
    Retell connects here for real-time conversation processing.

    Configure in Retell Dashboard:
        Custom LLM URL: wss://your-domain.com/webhook/retell/llm-websocket/{call_id}
    """
    await websocket.accept()
    logger.info(f"Retell WebSocket connected: {call_id}", extra={"call_id": call_id})

    try:
        await handle_retell_llm_websocket(websocket)
    except Exception as e:
        logger.error(f"WebSocket handler error: {e}", extra={"call_id": call_id})
    finally:
        logger.info(f"Retell WebSocket disconnected: {call_id}", extra={"call_id": call_id})


@router.post("")
async def retell_http_webhook(request: Request):
    """
    HTTP POST endpoint for Retell Free Plan.
    Receives transcript/text from Retell and returns the agent's response.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    from services.retell_service import handle_retell_http_webhook
    from config import settings
    response_text = await handle_retell_http_webhook(payload)
    
    return JSONResponse(content={
        "text": response_text,
        "calendly_link": settings.calendly_event_type_url
    })


@router.post("/call-events")
async def retell_call_events(request: Request):
    """
    HTTP endpoint for Retell call lifecycle webhooks.

    Events received:
    - call_started
    - call_ended
    - call_analyzed
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_type = payload.get("event", "unknown")
    call_data = payload.get("call", payload)

    logger.info(
        f"Retell call event: {event_type}",
        extra={"event_type": event_type, "call_id": call_data.get("call_id", "unknown")}
    )

    await handle_call_event(event_type, call_data)

    return JSONResponse(content={"status": "received", "event": event_type})
