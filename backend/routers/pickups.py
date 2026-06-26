"""FoodBridge — Pickups router: assign, status updates, stats."""

from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from typing import Optional
from models.schemas import PickupAssign, PickupStatusUpdate, PickupResponse, StatsSummary
from db.supabase_client import supabase
from services.whatsapp import (
    notify_donor_runner_assigned,
    notify_runner_new_pickup,
    notify_donor_delivered,
)

router = APIRouter(prefix="/pickups", tags=["Pickups"])


@router.post("/assign", response_model=PickupResponse, status_code=201)
async def assign_pickup(data: PickupAssign, background_tasks: BackgroundTasks):
    """
    Admin assigns a runner + receiver to a food listing.
    Creates a pickup record and sends WhatsApp notifications asynchronously.
    """
    # Verify listing exists and is available
    listing = (
        supabase.table("food_listings")
        .select("*, donors(name, address, phone)")
        .eq("id", data.listing_id)
        .single()
        .execute()
    )
    if not listing.data:
        raise HTTPException(status_code=404, detail="Listing not found.")
    if listing.data["status"] != "available":
        raise HTTPException(
            status_code=400,
            detail=f"Listing status is '{listing.data['status']}', expected 'available'.",
        )

    # Verify runner exists
    runner = (
        supabase.table("runners")
        .select("*")
        .eq("id", data.runner_id)
        .single()
        .execute()
    )
    if not runner.data:
        raise HTTPException(status_code=404, detail="Runner not found.")

    # Verify receiver exists
    receiver = (
        supabase.table("receivers")
        .select("*")
        .eq("id", data.receiver_id)
        .single()
        .execute()
    )
    if not receiver.data:
        raise HTTPException(status_code=404, detail="Receiver not found.")

    # Create pickup record
    now = datetime.now(timezone.utc).isoformat()
    pickup_data = {
        "listing_id": data.listing_id,
        "runner_id": data.runner_id,
        "receiver_id": data.receiver_id,
        "status": "runner_assigned",
        "assigned_at": now,
    }
    pickup_result = supabase.table("pickups").insert(pickup_data).execute()
    if not pickup_result.data:
        raise HTTPException(status_code=500, detail="Failed to create pickup.")

    # Update listing status to 'assigned'
    supabase.table("food_listings").update({"status": "assigned"}).eq(
        "id", data.listing_id
    ).execute()

    # Send WhatsApp notifications as background tasks (non-blocking)
    donor_info = listing.data.get("donors", {}) or {}
    donor_phone = donor_info.get("phone", "")
    donor_name = donor_info.get("name", "")
    donor_address = donor_info.get("address", "")

    if donor_phone:
        background_tasks.add_task(
            notify_donor_runner_assigned,
            donor_phone,
            runner.data["name"],
            runner.data["phone"],
        )

    background_tasks.add_task(
        notify_runner_new_pickup,
        runner.data["phone"],
        donor_name,
        donor_address,
        listing.data["food_type"],
        listing.data["quantity_meals"],
        listing.data["ready_time"],
        receiver.data["name"],
        receiver.data["address"],
    )

    return pickup_result.data[0]


@router.get("/", response_model=list[PickupResponse])
async def list_pickups():
    """List all pickups (admin view) with joined details."""
    result = (
        supabase.table("pickups")
        .select(
            "*, food_listings(food_type, quantity_meals, donor_id, donors(name, address, phone)), "
            "runners(name, phone), receivers(name, address)"
        )
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    pickups = []
    for item in result.data or []:
        listing_info = item.pop("food_listings", None) or {}
        runner_info = item.pop("runners", None) or {}
        receiver_info = item.pop("receivers", None) or {}
        donor_info = listing_info.pop("donors", None) or {}

        item["food_type"] = listing_info.get("food_type")
        item["quantity_meals"] = listing_info.get("quantity_meals")
        item["runner_name"] = runner_info.get("name")
        item["runner_phone"] = runner_info.get("phone")
        item["receiver_name"] = receiver_info.get("name")
        item["receiver_address"] = receiver_info.get("address")
        item["donor_name"] = donor_info.get("name")
        item["donor_address"] = donor_info.get("address")
        item["donor_phone"] = donor_info.get("phone")
        pickups.append(item)
    return pickups


@router.get("/stats/summary", response_model=StatsSummary)
async def stats_summary():
    """Aggregate stats: total pickups, total meals, avg time, active listings."""
    # Total pickups delivered
    delivered = (
        supabase.table("pickups")
        .select("id, meals_delivered, assigned_at, delivered_at", count="exact")
        .eq("status", "delivered")
        .execute()
    )
    total_pickups = delivered.count or 0
    total_meals = sum(
        (p.get("meals_delivered") or 0) for p in (delivered.data or [])
    )

    # Average pickup-to-delivery time in minutes
    times = []
    for p in delivered.data or []:
        if p.get("assigned_at") and p.get("delivered_at"):
            try:
                assigned = datetime.fromisoformat(p["assigned_at"].replace("Z", "+00:00"))
                delivered_at = datetime.fromisoformat(p["delivered_at"].replace("Z", "+00:00"))
                diff = (delivered_at - assigned).total_seconds() / 60
                times.append(diff)
            except Exception:
                pass
    avg_time = round(sum(times) / len(times), 1) if times else 0.0

    # Active listings right now
    active = (
        supabase.table("food_listings")
        .select("id", count="exact")
        .eq("status", "available")
        .execute()
    )
    active_listings = active.count or 0

    # This week stats
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    week_pickups = (
        supabase.table("pickups")
        .select("id, meals_delivered", count="exact")
        .eq("status", "delivered")
        .gte("delivered_at", week_ago)
        .execute()
    )
    pickups_this_week = week_pickups.count or 0
    meals_this_week = sum(
        (p.get("meals_delivered") or 0) for p in (week_pickups.data or [])
    )

    return StatsSummary(
        total_pickups=total_pickups,
        total_meals=total_meals,
        avg_time_minutes=avg_time,
        active_listings=active_listings,
        pickups_this_week=pickups_this_week,
        meals_this_week=meals_this_week,
    )


@router.get("/runner/{runner_id}", response_model=list[PickupResponse])
async def runner_pickups(runner_id: str, status: Optional[str] = Query(None)):
    """Get pickups assigned to a specific runner. Filter by status: 'active' or 'delivered'."""
    query = (
        supabase.table("pickups")
        .select(
            "*, food_listings(food_type, quantity_meals, ready_time, packaging, notes, donor_id, "
            "donors(name, address, phone)), runners(name, phone), receivers(name, address, phone)"
        )
        .eq("runner_id", runner_id)
    )

    if status == "active":
        query = query.neq("status", "delivered").neq("status", "failed")
    elif status == "delivered":
        query = query.eq("status", "delivered")

    result = query.order("created_at", desc=True).execute()

    pickups = []
    for item in result.data or []:
        listing_info = item.pop("food_listings", None) or {}
        runner_info = item.pop("runners", None) or {}
        receiver_info = item.pop("receivers", None) or {}
        donor_info = listing_info.pop("donors", None) or {}

        item["food_type"] = listing_info.get("food_type")
        item["quantity_meals"] = listing_info.get("quantity_meals")
        item["runner_name"] = runner_info.get("name")
        item["runner_phone"] = runner_info.get("phone")
        item["receiver_name"] = receiver_info.get("name")
        item["receiver_address"] = receiver_info.get("address")
        item["donor_name"] = donor_info.get("name")
        item["donor_address"] = donor_info.get("address")
        item["donor_phone"] = donor_info.get("phone")
        pickups.append(item)
    return pickups


@router.get("/{pickup_id}", response_model=PickupResponse)
async def get_pickup(pickup_id: str):
    """Get a single pickup detail."""
    result = (
        supabase.table("pickups")
        .select(
            "*, food_listings(food_type, quantity_meals, ready_time, packaging, notes, donor_id, "
            "donors(name, address, phone)), runners(name, phone), receivers(name, address, phone)"
        )
        .eq("id", pickup_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Pickup not found.")

    item = result.data
    listing_info = item.pop("food_listings", None) or {}
    runner_info = item.pop("runners", None) or {}
    receiver_info = item.pop("receivers", None) or {}
    donor_info = listing_info.pop("donors", None) or {}

    item["food_type"] = listing_info.get("food_type")
    item["quantity_meals"] = listing_info.get("quantity_meals")
    item["runner_name"] = runner_info.get("name")
    item["runner_phone"] = runner_info.get("phone")
    item["receiver_name"] = receiver_info.get("name")
    item["receiver_address"] = receiver_info.get("address")
    item["donor_name"] = donor_info.get("name")
    item["donor_address"] = donor_info.get("address")
    item["donor_phone"] = donor_info.get("phone")
    return item


@router.patch("/{pickup_id}/status", response_model=PickupResponse)
async def update_pickup_status(
    pickup_id: str, data: PickupStatusUpdate, background_tasks: BackgroundTasks
):
    """Runner updates pickup status (body: { status, notes, meals_delivered })."""
    current = (
        supabase.table("pickups")
        .select("*, food_listings(donor_id, donors(phone)), receivers(name)")
        .eq("id", pickup_id)
        .single()
        .execute()
    )
    if not current.data:
        raise HTTPException(status_code=404, detail="Pickup not found.")

    update_data: dict = {"status": data.status}
    if data.notes:
        update_data["runner_notes"] = data.notes

    now = datetime.now(timezone.utc).isoformat()

    if data.status == "food_collected":
        update_data["picked_up_at"] = now
    elif data.status == "delivered":
        update_data["delivered_at"] = now
        if data.meals_delivered is not None:
            update_data["meals_delivered"] = data.meals_delivered

        # Update listing status to 'delivered'
        supabase.table("food_listings").update({"status": "delivered"}).eq(
            "id", current.data["listing_id"]
        ).execute()

        # Send delivery confirmation to donor
        listing_info = current.data.get("food_listings", {}) or {}
        donor_info = listing_info.get("donors", {}) or {}
        donor_phone = donor_info.get("phone", "")
        receiver_info = current.data.get("receivers", {}) or {}
        receiver_name = receiver_info.get("name", "Unknown")

        if donor_phone and data.meals_delivered:
            background_tasks.add_task(
                notify_donor_delivered,
                donor_phone,
                data.meals_delivered,
                receiver_name,
            )

    result = (
        supabase.table("pickups")
        .update(update_data)
        .eq("id", pickup_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update pickup status.")
    return result.data[0]
