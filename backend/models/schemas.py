"""Pydantic v2 models for all FoodBridge database tables."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ─── DONORS ────────────────────────────────────────────────────────────────────


class DonorCreate(BaseModel):
    name: str = Field(..., min_length=1, description="Business name")
    type: str = Field(
        ..., pattern="^(restaurant|cafe|office_cafeteria|event_space|other)$"
    )
    contact_name: str = Field(..., min_length=1)
    phone: str = Field(..., pattern=r"^\+?[0-9]{10,13}$")
    address: str = Field(..., min_length=1)
    zone: str = Field(..., min_length=1)
    whatsapp_id: Optional[str] = None


class DonorResponse(BaseModel):
    id: UUID
    name: str
    type: str
    contact_name: str
    phone: str
    address: str
    zone: str
    whatsapp_id: Optional[str] = None
    verified: bool = False
    created_at: datetime


# ─── RECEIVERS ─────────────────────────────────────────────────────────────────


class ReceiverCreate(BaseModel):
    name: str = Field(..., min_length=1)
    type: str = Field(
        ..., pattern="^(ngo|shelter|community_kitchen|temple|other)$"
    )
    contact_name: str = Field(..., min_length=1)
    phone: str = Field(..., pattern=r"^\+?[0-9]{10,13}$")
    address: str = Field(..., min_length=1)
    zone: str = Field(..., min_length=1)
    capacity_meals: int = Field(default=50, ge=1)


class ReceiverResponse(BaseModel):
    id: UUID
    name: str
    type: str
    contact_name: str
    phone: str
    address: str
    zone: str
    capacity_meals: int
    verified: bool = False
    created_at: datetime


# ─── RUNNERS ───────────────────────────────────────────────────────────────────


class RunnerCreate(BaseModel):
    name: str = Field(..., min_length=1)
    phone: str = Field(..., pattern=r"^\+?[0-9]{10,13}$")
    zone: str = Field(..., min_length=1)
    vehicle_type: str = Field(
        ..., pattern="^(bicycle|motorcycle|on_foot|auto)$"
    )
    user_id: Optional[str] = None


class RunnerResponse(BaseModel):
    id: UUID
    name: str
    phone: str
    zone: str
    vehicle_type: str
    available: bool = True
    user_id: Optional[str] = None
    created_at: datetime


# ─── FOOD LISTINGS ─────────────────────────────────────────────────────────────


class ListingCreate(BaseModel):
    donor_id: str = Field(..., description="UUID of the registered donor")
    food_type: str = Field(..., min_length=1, description="e.g. Dal rice, 40 portions")
    quantity_meals: int = Field(..., ge=5, le=500)
    ready_time: datetime
    expiry_window: int = Field(default=120, ge=15, description="Minutes until food expires")
    notes: Optional[str] = None
    packaging: str = Field(
        ..., pattern="^(boxed|in_container|bagged|unpackaged)$"
    )


class ListingResponse(BaseModel):
    id: UUID
    donor_id: UUID
    food_type: str
    quantity_meals: int
    ready_time: datetime
    expiry_window: int
    notes: Optional[str] = None
    packaging: str
    status: str
    created_at: datetime
    # Joined fields (optional, populated when joining with donors)
    donor_name: Optional[str] = None
    donor_address: Optional[str] = None
    donor_phone: Optional[str] = None
    donor_zone: Optional[str] = None


# ─── PICKUPS ───────────────────────────────────────────────────────────────────


class PickupAssign(BaseModel):
    listing_id: str
    runner_id: str
    receiver_id: str


class PickupStatusUpdate(BaseModel):
    status: str = Field(
        ...,
        pattern="^(runner_assigned|en_route_pickup|food_collected|en_route_delivery|delivered|failed)$",
    )
    notes: Optional[str] = None
    meals_delivered: Optional[int] = None


class PickupResponse(BaseModel):
    id: UUID
    listing_id: UUID
    runner_id: Optional[UUID] = None
    receiver_id: Optional[UUID] = None
    status: str
    assigned_at: Optional[datetime] = None
    picked_up_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    meals_delivered: Optional[int] = None
    runner_notes: Optional[str] = None
    receiver_feedback: Optional[str] = None
    created_at: datetime
    # Joined fields
    listing: Optional[ListingResponse] = None
    runner_name: Optional[str] = None
    runner_phone: Optional[str] = None
    receiver_name: Optional[str] = None
    receiver_address: Optional[str] = None
    donor_name: Optional[str] = None
    donor_address: Optional[str] = None
    donor_phone: Optional[str] = None
    food_type: Optional[str] = None
    quantity_meals: Optional[int] = None


class StatsSummary(BaseModel):
    total_pickups: int = 0
    total_meals: int = 0
    avg_time_minutes: float = 0.0
    active_listings: int = 0
    pickups_this_week: int = 0
    meals_this_week: int = 0
