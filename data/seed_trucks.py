"""
Seed script — inserts the 4 off-road trucks into Supabase.
Can also be used to verify demo data is correct.

Usage:
    python -m data.seed_trucks
"""

import json
from services.supabase_service import DEMO_TRUCKS, _get_client
from utils.logger import get_logger

logger = get_logger("seed_trucks")


# ── Supabase Table Schema (for reference) ──
TRUCKS_TABLE_SQL = """
-- Run this in your Supabase SQL editor to create tables:

CREATE TABLE IF NOT EXISTS trucks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    model TEXT NOT NULL,
    year INTEGER NOT NULL,
    price NUMERIC NOT NULL,
    engine TEXT,
    horsepower INTEGER,
    torque TEXT,
    drivetrain TEXT,
    suspension TEXT,
    tires TEXT,
    features JSONB DEFAULT '[]',
    description TEXT,
    image_url TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leads (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    caller_id TEXT UNIQUE NOT NULL,
    customer_name TEXT,
    vehicle_id TEXT,
    vehicle_name TEXT,
    intent TEXT DEFAULT 'low',
    qualification_status TEXT DEFAULT 'unqualified',
    objections JSONB DEFAULT '[]',
    objections_handled BOOLEAN DEFAULT FALSE,
    booking_status TEXT DEFAULT 'none',
    escalation_flag BOOLEAN DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS call_logs (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    call_id TEXT NOT NULL,
    caller_id TEXT,
    customer_name TEXT,
    transcript TEXT,
    summary TEXT,
    duration_seconds INTEGER,
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    saved_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bookings (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    caller_id TEXT,
    customer_name TEXT,
    vehicle_id TEXT,
    vehicle_name TEXT,
    slot TEXT,
    confirmed BOOLEAN DEFAULT FALSE,
    event_id TEXT,
    source TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
"""


def seed_trucks():
    """Insert the 4 demo trucks into Supabase."""
    client = _get_client()

    if not client:
        print("\n" + "=" * 60)
        print("⚠️  Supabase not configured!")
        print("=" * 60)
        print("\nTo seed data, configure these in your .env:")
        print("  SUPABASE_URL=https://your-project.supabase.co")
        print("  SUPABASE_KEY=your_service_role_key")
        print("\nFirst, create tables by running this SQL in Supabase:")
        print(TRUCKS_TABLE_SQL)
        print("\n📦 Demo trucks available in-memory (no database needed):")
        for truck in DEMO_TRUCKS:
            print(f"  • {truck['name']} — ${truck['price']:,.0f} — {truck['engine']}")
        print()
        return

    print("\n🚛 Seeding truck inventory into Supabase...\n")

    for truck in DEMO_TRUCKS:
        try:
            # Convert features list to JSON for Supabase
            truck_data = {**truck}
            truck_data["features"] = json.dumps(truck_data["features"])

            result = client.table("trucks").upsert(
                truck_data, on_conflict="id"
            ).execute()

            if result.data:
                print(f"  ✅ {truck['name']} (${truck['price']:,.0f})")
            else:
                print(f"  ⚠️  {truck['name']} — no data returned")

        except Exception as e:
            print(f"  ❌ {truck['name']} — Error: {e}")

    print(f"\n✅ Seeding complete! {len(DEMO_TRUCKS)} trucks inserted.\n")


if __name__ == "__main__":
    seed_trucks()
