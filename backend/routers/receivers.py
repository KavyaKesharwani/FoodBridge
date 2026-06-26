"""FoodBridge — Receivers router: registration, listing, verification."""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.schemas import ReceiverCreate, ReceiverResponse
from db.supabase_client import supabase

router = APIRouter(prefix="/receivers", tags=["Receivers"])


@router.post("/register", response_model=ReceiverResponse, status_code=201)
async def register_receiver(receiver: ReceiverCreate):
    """Onboard a new receiver organization (admin only)."""
    existing = (
        supabase.table("receivers")
        .select("id")
        .eq("phone", receiver.phone)
        .execute()
    )
    if existing.data:
        raise HTTPException(status_code=409, detail="Phone number already registered.")

    result = (
        supabase.table("receivers")
        .insert(receiver.model_dump())
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to register receiver.")
    return result.data[0]


@router.get("/", response_model=list[ReceiverResponse])
async def list_receivers(zone: Optional[str] = Query(None)):
    """List all verified receivers, optionally filtered by zone."""
    query = supabase.table("receivers").select("*")
    if zone:
        query = query.eq("zone", zone)
    result = query.order("capacity_meals", desc=True).execute()
    return result.data or []


@router.patch("/{receiver_id}/verify", response_model=ReceiverResponse)
async def verify_receiver(receiver_id: str):
    """Toggle receiver verification status (admin only)."""
    current = (
        supabase.table("receivers")
        .select("verified")
        .eq("id", receiver_id)
        .single()
        .execute()
    )
    if not current.data:
        raise HTTPException(status_code=404, detail="Receiver not found.")

    new_status = not current.data["verified"]
    result = (
        supabase.table("receivers")
        .update({"verified": new_status})
        .eq("id", receiver_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update receiver.")
    return result.data[0]
