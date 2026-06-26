"""
FoodBridge — Auto-assignment logic for matching runners and receivers to listings.

Zone-based matching with load balancing (fewest active pickups) and capacity sorting.
"""

from datetime import datetime, timezone
from db.supabase_client import supabase


def get_available_runners_for_zone(zone: str) -> list[dict]:
    """
    Fetch available runners in the given zone, sorted by fewest active pickups first.
    Returns a list of runner dicts with an `active_pickup_count` field.
    """
    # Get all available runners in this zone
    result = (
        supabase.table("runners")
        .select("*")
        .eq("zone", zone)
        .eq("available", True)
        .execute()
    )
    runners = result.data or []

    # For each runner, count their active (non-delivered, non-failed) pickups
    for runner in runners:
        pickup_result = (
            supabase.table("pickups")
            .select("id", count="exact")
            .eq("runner_id", runner["id"])
            .not_.is_("status", "null")
            .neq("status", "delivered")
            .neq("status", "failed")
            .execute()
        )
        runner["active_pickup_count"] = pickup_result.count or 0

    # Sort by fewest active pickups first (load balancing)
    runners.sort(key=lambda r: r["active_pickup_count"])
    return runners


def get_receivers_for_zone(zone: str) -> list[dict]:
    """
    Fetch verified receivers in the given zone, sorted by highest capacity first.
    """
    result = (
        supabase.table("receivers")
        .select("*")
        .eq("zone", zone)
        .eq("verified", True)
        .order("capacity_meals", desc=True)
        .execute()
    )
    return result.data or []


def check_urgency(ready_time: str, expiry_window: int) -> bool:
    """
    Check if a listing is URGENT.
    A listing is urgent if ready_time + expiry_window is less than 90 minutes from now.
    """
    try:
        if isinstance(ready_time, str):
            # Parse ISO format datetime string
            ready_dt = datetime.fromisoformat(ready_time.replace("Z", "+00:00"))
        else:
            ready_dt = ready_time

        from datetime import timedelta

        expiry_dt = ready_dt + timedelta(minutes=expiry_window)
        now = datetime.now(timezone.utc)
        time_remaining = (expiry_dt - now).total_seconds() / 60

        return time_remaining < 90
    except Exception:
        return False
