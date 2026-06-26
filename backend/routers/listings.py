"""FoodBridge — Food Listings router: create, list, cancel, filter."""

from fastapi import APIRouter, HTTPException
from models.schemas import ListingCreate, ListingResponse
from db.supabase_client import supabase

router = APIRouter(prefix="/listings", tags=["Listings"])


@router.post("/", response_model=ListingResponse, status_code=201)
async def create_listing(listing: ListingCreate):
    """Create a new food listing (donor submits surplus alert)."""
    # Verify donor exists
    donor = (
        supabase.table("donors")
        .select("id, name")
        .eq("id", listing.donor_id)
        .execute()
    )
    if not donor.data:
        raise HTTPException(status_code=404, detail="Donor not found.")

    data = listing.model_dump()
    data["ready_time"] = listing.ready_time.isoformat()

    result = supabase.table("food_listings").insert(data).execute()
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create listing.")
    return result.data[0]


@router.get("/available", response_model=list[ListingResponse])
async def list_available():
    """All listings with status='available' (admin + runners)."""
    result = (
        supabase.table("food_listings")
        .select("*, donors(name, address, phone, zone)")
        .eq("status", "available")
        .order("created_at", desc=True)
        .execute()
    )
    listings = []
    for item in result.data or []:
        donor_info = item.pop("donors", None) or {}
        item["donor_name"] = donor_info.get("name")
        item["donor_address"] = donor_info.get("address")
        item["donor_phone"] = donor_info.get("phone")
        item["donor_zone"] = donor_info.get("zone")
        listings.append(item)
    return listings


@router.get("/donor/{donor_id}", response_model=list[ListingResponse])
async def list_by_donor(donor_id: str):
    """All listings by a specific donor."""
    result = (
        supabase.table("food_listings")
        .select("*")
        .eq("donor_id", donor_id)
        .order("created_at", desc=True)
        .execute()
    )
    return result.data or []


@router.get("/{listing_id}", response_model=ListingResponse)
async def get_listing(listing_id: str):
    """Get a single listing detail with donor info."""
    result = (
        supabase.table("food_listings")
        .select("*, donors(name, address, phone, zone)")
        .eq("id", listing_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Listing not found.")
    item = result.data
    donor_info = item.pop("donors", None) or {}
    item["donor_name"] = donor_info.get("name")
    item["donor_address"] = donor_info.get("address")
    item["donor_phone"] = donor_info.get("phone")
    item["donor_zone"] = donor_info.get("zone")
    return item


@router.patch("/{listing_id}/cancel", response_model=ListingResponse)
async def cancel_listing(listing_id: str):
    """Cancel a food listing."""
    current = (
        supabase.table("food_listings")
        .select("status")
        .eq("id", listing_id)
        .single()
        .execute()
    )
    if not current.data:
        raise HTTPException(status_code=404, detail="Listing not found.")

    if current.data["status"] not in ("available", "assigned"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel listing with status '{current.data['status']}'.",
        )

    result = (
        supabase.table("food_listings")
        .update({"status": "cancelled"})
        .eq("id", listing_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to cancel listing.")
    return result.data[0]
