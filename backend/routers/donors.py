"""FoodBridge — Donors router: registration, listing, verification."""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.schemas import DonorCreate, DonorResponse
from db.supabase_client import supabase

router = APIRouter(prefix="/donors", tags=["Donors"])


@router.post("/register", response_model=DonorResponse, status_code=201)
async def register_donor(donor: DonorCreate):
    """Onboard a new food donor (public, no auth required)."""
    # Check if phone already registered
    existing = (
        supabase.table("donors")
        .select("id")
        .eq("phone", donor.phone)
        .execute()
    )
    if existing.data:
        raise HTTPException(status_code=409, detail="Phone number already registered.")

    result = (
        supabase.table("donors")
        .insert(donor.model_dump())
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to register donor.")
    return result.data[0]


@router.get("/", response_model=list[DonorResponse])
async def list_donors(phone: Optional[str] = Query(None)):
    """List all donors, optionally filtered by phone number."""
    query = supabase.table("donors").select("*")
    if phone:
        # Strip any whatsapp: prefix
        clean_phone = phone.replace("whatsapp:", "")
        query = query.eq("phone", clean_phone)
    result = query.order("created_at", desc=True).execute()
    return result.data or []


@router.get("/{donor_id}", response_model=DonorResponse)
async def get_donor(donor_id: str):
    """Get a single donor profile by ID."""
    result = (
        supabase.table("donors")
        .select("*")
        .eq("id", donor_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Donor not found.")
    return result.data


@router.patch("/{donor_id}/verify", response_model=DonorResponse)
async def verify_donor(donor_id: str):
    """Toggle donor verification status (admin only)."""
    # Get current status
    current = (
        supabase.table("donors")
        .select("verified")
        .eq("id", donor_id)
        .single()
        .execute()
    )
    if not current.data:
        raise HTTPException(status_code=404, detail="Donor not found.")

    new_status = not current.data["verified"]
    result = (
        supabase.table("donors")
        .update({"verified": new_status})
        .eq("id", donor_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update donor.")
    return result.data[0]
