"""
API routes for trucks, leads, and calls — REST endpoints for dashboard / admin use.
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional
from services import supabase_service
from agent.sales_agent import get_agent
from utils.logger import get_logger

logger = get_logger("call_routes")
router = APIRouter(prefix="/api", tags=["API"])


# ═══════════════════════════════════════
# TRUCKS
# ═══════════════════════════════════════

@router.get("/trucks")
async def list_trucks():
    """Get all trucks in inventory."""
    trucks = supabase_service.get_all_trucks()
    return JSONResponse(content={"trucks": trucks, "total": len(trucks)})


@router.get("/trucks/{name}")
async def get_truck(name: str):
    """Get a specific truck by name."""
    truck = supabase_service.get_truck_by_name(name)
    if not truck:
        raise HTTPException(status_code=404, detail=f"Truck '{name}' not found")
    return JSONResponse(content=truck)


# ═══════════════════════════════════════
# LEADS
# ═══════════════════════════════════════

@router.get("/leads")
async def list_leads():
    """List all leads (requires Supabase connection)."""
    client = supabase_service._get_client()
    if not client:
        return JSONResponse(
            content={"leads": [], "message": "Supabase not configured — no lead data available"},
            status_code=200,
        )
    try:
        result = client.table("leads").select("*").order("created_at", desc=True).execute()
        return JSONResponse(content={"leads": result.data, "total": len(result.data)})
    except Exception as e:
        logger.error(f"Failed to fetch leads: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch leads")


@router.get("/leads/{caller_id}")
async def get_lead(caller_id: str):
    """Get a lead by caller ID."""
    lead = supabase_service.get_lead(caller_id)
    if not lead:
        raise HTTPException(status_code=404, detail=f"Lead not found for caller: {caller_id}")
    return JSONResponse(content=lead)


# ═══════════════════════════════════════
# CALLS
# ═══════════════════════════════════════

@router.get("/calls")
async def list_calls():
    """List recent call logs (requires Supabase connection)."""
    client = supabase_service._get_client()
    if not client:
        return JSONResponse(
            content={"calls": [], "message": "Supabase not configured — no call data available"},
            status_code=200,
        )
    try:
        result = client.table("call_logs").select("*").order("saved_at", desc=True).limit(50).execute()
        return JSONResponse(content={"calls": result.data, "total": len(result.data)})
    except Exception as e:
        logger.error(f"Failed to fetch calls: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch call logs")


# ═══════════════════════════════════════
# ACTIVE SESSIONS (in-memory)
# ═══════════════════════════════════════

@router.get("/sessions")
async def list_active_sessions():
    """List currently active call sessions."""
    agent = get_agent()
    sessions = []
    for call_id, state in agent._sessions.items():
        sessions.append({
            "call_id": call_id,
            "caller_id": state.caller_id,
            "customer_name": state.customer_name,
            "vehicle_interest": state.vehicle_name,
            "intent": state.intent.value,
            "booking_status": state.booking_status.value,
            "escalation": state.escalation_flag,
        })
    return JSONResponse(content={"active_sessions": sessions, "total": len(sessions)})


# ═══════════════════════════════════════
# TEST / CHAT (for testing without Retell)
# ═══════════════════════════════════════

@router.post("/chat")
async def chat_test(
    message: str = Query(..., description="Customer message to send to agent"),
    call_id: str = Query(default="test_call_001", description="Call session ID"),
    caller_id: str = Query(default="+1234567890", description="Caller phone number"),
):
    """
    Test endpoint — simulate a customer message without Retell.
    Useful for development and debugging.
    """
    agent = get_agent()
    response = await agent.process_message(
        call_id=call_id,
        user_message=message,
        caller_id=caller_id,
    )
    return JSONResponse(content={
        "agent_response": response,
        "call_id": call_id,
        "session_state": agent.get_session(call_id).to_context_string() if agent.get_session(call_id) else None,
    })
