"""
Health check endpoint.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from datetime import datetime, timezone

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Server health check."""
    return JSONResponse(content={
        "status": "ok",
        "service": "Thunder Road AI Sales Agent",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
    })
