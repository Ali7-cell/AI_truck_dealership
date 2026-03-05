"""
FastAPI Application — Thunder Road Off-Road Trucks AI Sales Agent
Main entrypoint for the backend server.
"""

import time
import uuid
import traceback
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from routers import retell_webhook, call_routes, health
from utils.logger import get_logger

logger = get_logger("main")

# ── Create FastAPI App ──
app = FastAPI(
    title="Thunder Road AI Sales Agent",
    description=(
        "AI-powered sales agent for Thunder Road Off-Road Trucks dealership. "
        "Handles inbound calls, truck inquiries, objection handling, lead qualification, "
        "and test drive booking through Retell voice integration."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS Middleware ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Observability Middleware ──
@app.middleware("http")
async def request_tracing_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID", str(uuid.uuid4()))
    request.state.trace_id = trace_id
    
    start_time = time.time()
    logger.info(
        f"Incoming request: {request.method} {request.url.path}",
        extra={"trace_id": trace_id, "event_type": "request_start"}
    )
    
    response = await call_next(request)
    
    duration_ms = round((time.time() - start_time) * 1000, 2)
    logger.info(
        f"Request completed: {response.status_code}",
        extra={
            "trace_id": trace_id,
            "event_type": "request_end",
            "duration_ms": duration_ms,
            "status_code": response.status_code
        }
    )
    response.headers["X-Trace-ID"] = trace_id
    return response

# ── Global Exception Handler ──
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    trace_id = getattr(request.state, "trace_id", "unknown")
    logger.error(
        f"Unhandled Exception: {exc}",
        extra={
            "trace_id": trace_id,
            "event_type": "unhandled_exception",
            "error": str(exc),
            "traceback": traceback.format_exc()
        }
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred while processing your request.",
            "trace_id": trace_id
        }
    )

# ── Mount Routers ──
app.include_router(health.router)
app.include_router(retell_webhook.router)
app.include_router(call_routes.router)


@app.get("/")
def root():
    return {
        "status": "running",
        "service": "AI Truck Dealership Sales Agent",
        "message": "Server is live and ready to handle sales calls and test drive bookings.",
        "integrations": ["Retell Voice", "Supabase Database", "Calendly Booking", "Slack Notifications"]
    }

# ── Startup Event ──
@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("🚛 Thunder Road AI Sales Agent — Starting Up")
    logger.info("=" * 60)

    # Initialize the agent singleton
    from agent.sales_agent import get_agent
    agent = get_agent()
    logger.info("✅ Sales Agent initialized")

    # Log configuration status
    from config import settings
    logger.info(f"  LLM Model:    {settings.openai_model}")
    logger.info(f"  LLM Base URL: {settings.openai_base_url}")
    logger.info(f"  Retell:       {'✅ Configured' if settings.retell_api_key else '⚠️  Not configured'}")
    logger.info(f"  Supabase:     {'✅ Configured' if settings.supabase_url else '⚠️  Not configured (using demo data)'}")
    logger.info(f"  Google Cal:   {'✅ Configured' if settings.google_calendar_id else '⚠️  Not configured'}")
    logger.info(f"  Calendly:     {'✅ Configured' if settings.calendly_api_key else '⚠️  Not configured'}")
    logger.info(f"  Slack:        {'✅ Configured' if settings.slack_webhook_url else '⚠️  Not configured'}")
    logger.info("=" * 60)
    logger.info(f"📡 Server ready at http://{settings.host}:{settings.port}")
    logger.info(f"📄 API Docs at http://{settings.host}:{settings.port}/docs")
    logger.info("=" * 60)


# ── Shutdown Event ──
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("🛑 Thunder Road AI Sales Agent — Shutting Down")


# ── Run directly ──
if __name__ == "__main__":
    import uvicorn
    from config import settings
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level="info",
    )
