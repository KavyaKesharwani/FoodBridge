"""FoodBridge — Runners router: registration, availability, listing."""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.schemas import RunnerCreate, RunnerResponse
from db.supabase_client import supabase

router = APIRouter(prefix="/runners", tags=["Runners"])


@router.post("/register", response_model=RunnerResponse, status_code=201)
async def register_runner(runner: RunnerCreate):
    """Register a new delivery runner (admin only)."""
    existing = (
        supabase.table("runners")
        .select("id")
        .eq("phone", runner.phone)
        .execute()
    )
    if existing.data:
        raise HTTPException(status_code=409, detail="Phone number already registered.")

    result = (
        supabase.table("runners")
        .insert(runner.model_dump())
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to register runner.")
    return result.data[0]


@router.get("/available", response_model=list[RunnerResponse])
async def list_available_runners(zone: Optional[str] = Query(None)):
    """List runners with available=true, optionally filtered by zone."""
    query = supabase.table("runners").select("*").eq("available", True)
    if zone:
        query = query.eq("zone", zone)
    result = query.order("created_at", desc=True).execute()
    return result.data or []


@router.patch("/{runner_id}/availability", response_model=RunnerResponse)
async def toggle_availability(runner_id: str):
    """Toggle runner available true/false."""
    current = (
        supabase.table("runners")
        .select("available")
        .eq("id", runner_id)
        .single()
        .execute()
    )
    if not current.data:
        raise HTTPException(status_code=404, detail="Runner not found.")

    new_status = not current.data["available"]
    result = (
        supabase.table("runners")
        .update({"available": new_status})
        .eq("id", runner_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update runner.")
    return result.data[0]
