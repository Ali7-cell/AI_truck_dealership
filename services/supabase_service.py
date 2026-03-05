"""
Supabase service — CRUD operations for trucks, leads, call logs, and bookings.
"""

from typing import Optional, List
from utils.logger import get_logger
from config import settings

logger = get_logger("supabase_service")

# ── Supabase Client ──
_client = None


def _get_client():
    global _client
    if _client is None:
        if not settings.supabase_url or not settings.supabase_key or \
           settings.supabase_url == "https://your-project.supabase.co":
            return None
        try:
            from supabase import create_client
            _client = create_client(settings.supabase_url, settings.supabase_key)
        except ImportError:
            logger.warning("supabase package not installed — using demo mode")
            return None
        except Exception as e:
            logger.error(f"Supabase client init failed: {e}")
            return None
    return _client


# ═══════════════════════════════════════
# TRUCK OPERATIONS
# ═══════════════════════════════════════

# In-memory fallback truck data for demo / testing
DEMO_TRUCKS = [
    {
        "id": "truck_001",
        "name": "Trail Blazer X1",
        "model": "X1",
        "year": 2025,
        "price": 62000,
        "engine": "6.2L V8",
        "horsepower": 420,
        "torque": "460 lb-ft",
        "drivetrain": "4WD with locking differentials",
        "suspension": "6-inch lifted, FOX 2.5 Performance Elite shocks",
        "tires": "35-inch BFGoodrich KO2 All-Terrain",
        "features": [
            "Safari snorkel intake",
            "Steel rock sliders",
            "12,000 lb Warn winch",
            "LED light bar (50-inch)",
            "Custom skid plates",
            "Bedliner-coated exterior",
            "Leather interior with heated seats",
            "360-degree camera system"
        ],
        "description": "The Trail Blazer X1 is your all-purpose off-road warrior. Built on a lifted 4x4 platform with a powerful V8, it conquers rocky trails, river crossings, and muddy backroads with ease. The safari snorkel and steel rock sliders mean this truck doesn't just visit the trail — it owns it.",
        "image_url": ""
    },
    {
        "id": "truck_002",
        "name": "Mountain King Pro",
        "model": "MKP",
        "year": 2025,
        "price": 78500,
        "engine": "3.0L Turbo Diesel V6",
        "horsepower": 305,
        "torque": "555 lb-ft",
        "drivetrain": "4WD with front & rear locking differentials",
        "suspension": "King 2.5 Remote Reservoir shocks, 4-inch lift",
        "tires": "37-inch Nitto Ridge Grappler",
        "features": [
            "Front & rear ARB air lockers",
            "15,000 lb Warn Zeon winch",
            "Dual LED light bars (40-inch + roof pods)",
            "Onboard air compressor",
            "Long-range 45-gallon fuel tank",
            "Custom steel front bumper with bull bar",
            "Rooftop tent mounting system",
            "Premium Recaro off-road seats"
        ],
        "description": "The Mountain King Pro is the ultimate overlanding machine. Diesel torque, locking diffs, and a 45-gallon tank mean you can go farther and stay longer than anything else on the trail. With the onboard air compressor and rooftop tent mount, this truck is ready for multi-day expeditions.",
        "image_url": ""
    },
    {
        "id": "truck_003",
        "name": "Desert Storm GT",
        "model": "DSGT",
        "year": 2025,
        "price": 85000,
        "engine": "3.5L Twin-Turbo V6",
        "horsepower": 450,
        "torque": "510 lb-ft",
        "drivetrain": "4WD with electronic limited-slip differential",
        "suspension": "Long-travel Baja suspension, 14-inch travel, FOX 3.0 IBP shocks",
        "tires": "35-inch BFGoodrich KR3 Baja",
        "features": [
            "Full Baja-spec long-travel suspension",
            "Reinforced roll cage",
            "Racing harness ready",
            "Chase rack with integrated light bar",
            "Dual exhaust with performance tune",
            "High-flow intercooler",
            "Carbon fiber hood and fenders",
            "Premium Alcantara interior"
        ],
        "description": "The Desert Storm GT is pure adrenaline, built for high-speed desert running. Long-travel suspension soaks up everything the dunes throw at you, while the twin-turbo V6 delivers explosive acceleration. This is the truck for drivers who want to feel like they're racing the Baja 1000 every weekend.",
        "image_url": ""
    },
    {
        "id": "truck_004",
        "name": "Thunder Ridge SR",
        "model": "TRSR",
        "year": 2025,
        "price": 95000,
        "engine": "6.7L Turbo Diesel V8",
        "horsepower": 475,
        "torque": "650 lb-ft",
        "drivetrain": "4WD with portal axles",
        "suspension": "8-inch lifted, triple-bypass King shocks",
        "tires": "37-inch Mickey Thompson Baja Boss",
        "features": [
            "Military-grade portal axles",
            "Triple-bypass King shocks",
            "Front & rear ARB lockers",
            "20,000 lb Warn Ascent winch",
            "Full underbody armor plating",
            "LED light bar array (6 pods)",
            "Satellite communication system",
            "Premium leather interior with climate-controlled seats",
            "Built-in air compressor with tire management system"
        ],
        "description": "The Thunder Ridge SR is the absolute pinnacle of off-road engineering. Portal axles give you massive ground clearance without oversized tires, while the 6.7L diesel delivers earth-moving torque. Full armor plating, satellite comms, and a 20,000 lb winch make this the truck you\'d choose for the end of the world — or just the most extreme trails on the planet.",
        "image_url": ""
    }
]


def get_truck_by_name(name: str) -> Optional[dict]:
    """Fetch a truck by name (case-insensitive partial match)."""
    client = _get_client()

    if client:
        try:
            result = client.table("trucks").select("*").ilike("name", f"%{name}%").execute()
            if result.data:
                return result.data[0]
        except Exception as e:
            logger.error(f"Supabase truck query failed: {e}")

    # Fallback to demo data
    name_lower = name.lower()
    for truck in DEMO_TRUCKS:
        if name_lower in truck["name"].lower() or name_lower in truck["model"].lower():
            return truck
    return None


def get_all_trucks() -> List[dict]:
    """Fetch all trucks from inventory."""
    client = _get_client()

    if client:
        try:
            result = client.table("trucks").select("*").execute()
            if result.data:
                return result.data
        except Exception as e:
            logger.error(f"Supabase truck list failed: {e}")

    return DEMO_TRUCKS


# ═══════════════════════════════════════
# LEAD OPERATIONS
# ═══════════════════════════════════════

def upsert_lead(lead_data: dict) -> dict:
    """Create or update a lead record."""
    client = _get_client()

    if client:
        try:
            result = client.table("leads").upsert(
                lead_data, on_conflict="caller_id"
            ).execute()
            if result.data:
                logger.info(f"Lead upserted: {lead_data.get('caller_id')}")
                return result.data[0]
        except Exception as e:
            logger.error(f"Supabase lead upsert failed: {e}")

    logger.info(f"Lead saved (in-memory): {lead_data.get('caller_id', 'unknown')}")
    return lead_data


def get_lead(caller_id: str) -> Optional[dict]:
    """Retrieve a lead by caller ID."""
    client = _get_client()

    if client:
        try:
            result = client.table("leads").select("*").eq("caller_id", caller_id).execute()
            if result.data:
                return result.data[0]
        except Exception as e:
            logger.error(f"Supabase lead query failed: {e}")

    return None


# ═══════════════════════════════════════
# CALL LOG OPERATIONS
# ═══════════════════════════════════════

def save_call_log(call_data: dict) -> dict:
    """Save a call transcript and summary."""
    client = _get_client()

    if client:
        try:
            result = client.table("call_logs").insert(call_data).execute()
            if result.data:
                logger.info(f"Call log saved: {call_data.get('call_id')}")
                return result.data[0]
        except Exception as e:
            logger.error(f"Supabase call log save failed: {e}")

    logger.info(f"Call log saved (in-memory): {call_data.get('call_id', 'unknown')}")
    return call_data


# ═══════════════════════════════════════
# BOOKING OPERATIONS
# ═══════════════════════════════════════

def save_booking(booking_data: dict) -> dict:
    """Save a confirmed test drive booking."""
    client = _get_client()

    if client:
        try:
            result = client.table("bookings").insert(booking_data).execute()
            if result.data:
                logger.info(f"Booking saved: {booking_data.get('caller_id')}")
                return result.data[0]
        except Exception as e:
            logger.error(f"Supabase booking save failed: {e}")

    logger.info(f"Booking saved (in-memory): {booking_data.get('caller_id', 'unknown')}")
    return booking_data
