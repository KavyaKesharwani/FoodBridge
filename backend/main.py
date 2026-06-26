"""
FoodBridge — FastAPI Backend
Surplus meal pickup network API.
"""

import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from routers import donors, receivers, runners, listings, pickups, webhooks
from db.supabase_client import supabase


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    # Verify Supabase connection on startup
    try:
        result = supabase.table("donors").select("id").limit(1).execute()
        print("[OK] Supabase connection verified.")
    except Exception as e:
        print(f"[WARNING] Supabase connection warning: {e}")
    yield


app = FastAPI(
    title="FoodBridge API",
    description="Hyperlocal food rescue platform — surplus meal pickup network.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend origin
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all routers
app.include_router(donors.router)
app.include_router(receivers.router)
app.include_router(runners.router)
app.include_router(listings.router)
app.include_router(pickups.router)
app.include_router(webhooks.router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint — verifies database connectivity."""
    try:
        supabase.table("donors").select("id").limit(1).execute()
        return {"status": "healthy", "db": "connected"}
    except Exception as e:
        return {"status": "degraded", "db": "error", "detail": str(e)}
