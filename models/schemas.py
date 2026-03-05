"""
Pydantic data models for trucks, leads, bookings, call sessions, and runtime state.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


# ── Enums ──

class IntentLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


class QualificationStatus(str, Enum):
    UNQUALIFIED = "unqualified"
    QUALIFYING = "qualifying"
    QUALIFIED = "qualified"


class BookingStatus(str, Enum):
    NONE = "none"
    PENDING = "pending"
    BOOKED = "booked"
    CANCELLED = "cancelled"


# ── Truck Model ──

class Truck(BaseModel):
    id: Optional[str] = None
    name: str
    model: str
    year: int
    price: float
    engine: str
    horsepower: int
    torque: str
    drivetrain: str
    suspension: str
    tires: str
    features: List[str] = Field(default_factory=list)
    description: str = ""
    image_url: str = ""
    created_at: Optional[datetime] = None


# ── Lead Model ──

class Lead(BaseModel):
    id: Optional[str] = None
    caller_id: str
    customer_name: Optional[str] = None
    vehicle_id: Optional[str] = None
    vehicle_name: Optional[str] = None
    intent: IntentLevel = IntentLevel.LOW
    qualification_status: QualificationStatus = QualificationStatus.UNQUALIFIED
    objections: List[str] = Field(default_factory=list)
    objections_handled: bool = False
    booking_status: BookingStatus = BookingStatus.NONE
    escalation_flag: bool = False
    notes: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ── Booking Model ──

class Booking(BaseModel):
    id: Optional[str] = None
    lead_id: Optional[str] = None
    caller_id: str
    customer_name: str
    vehicle_id: Optional[str] = None
    vehicle_name: str
    slot: str  # ISO datetime string
    confirmed: bool = False
    calendly_event_id: Optional[str] = None
    google_event_id: Optional[str] = None
    created_at: Optional[datetime] = None


# ── Call Session ──

class CallSession(BaseModel):
    id: Optional[str] = None
    call_id: str
    caller_id: Optional[str] = None
    customer_name: Optional[str] = None
    transcript: str = ""
    summary: str = ""
    duration_seconds: Optional[int] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None


# ── Runtime Call State (in-memory per call) ──

class CallState(BaseModel):
    """Structured state variables maintained during a live call."""
    call_id: str
    caller_id: Optional[str] = None
    customer_name: Optional[str] = None
    vehicle_id: Optional[str] = None
    vehicle_name: Optional[str] = None
    intent: IntentLevel = IntentLevel.LOW
    objections_raised: List[str] = Field(default_factory=list)
    objections_handled: bool = False
    qualification_status: QualificationStatus = QualificationStatus.UNQUALIFIED
    availability_checked: bool = False
    booking_status: BookingStatus = BookingStatus.NONE
    escalation_flag: bool = False
    conversation_history: List[dict] = Field(default_factory=list)

    def to_context_string(self) -> str:
        """Serialize state for injection into agent context."""
        return (
            f"Call ID: {self.call_id}\n"
            f"Caller: {self.caller_id or 'Unknown'}\n"
            f"Customer Name: {self.customer_name or 'Not provided'}\n"
            f"Vehicle Interest: {self.vehicle_name or 'Not identified'}\n"
            f"Intent Level: {self.intent.value}\n"
            f"Objections: {', '.join(self.objections_raised) if self.objections_raised else 'None'}\n"
            f"Objections Handled: {self.objections_handled}\n"
            f"Qualification: {self.qualification_status.value}\n"
            f"Availability Checked: {self.availability_checked}\n"
            f"Booking Status: {self.booking_status.value}\n"
            f"Escalation Flag: {self.escalation_flag}"
        )


# ── Retell Webhook Payloads ──

class RetellRequest(BaseModel):
    """Incoming message from Retell Custom LLM WebSocket."""
    interaction_type: Optional[str] = None  # "call_details", "update_only", "response_required", "reminder"
    call_id: Optional[str] = None
    transcript: Optional[List[dict]] = None
    from_number: Optional[str] = None
    to_number: Optional[str] = None


class RetellResponse(BaseModel):
    """Outgoing response to Retell Custom LLM WebSocket."""
    response_id: int = 0
    content: str = ""
    content_complete: bool = True
    end_call: bool = False
