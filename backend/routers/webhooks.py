"""FoodBridge — Twilio WhatsApp inbound webhook handler."""

import os
from fastapi import APIRouter, Request
from fastapi.responses import Response
from db.supabase_client import supabase

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")


async def get_latest_listing_by_phone(phone: str) -> dict | None:
    """Look up the most recent food listing for a donor by phone number."""
    # Find the donor by phone
    donor_result = (
        supabase.table("donors")
        .select("id")
        .eq("phone", phone)
        .execute()
    )
    if not donor_result.data:
        return None

    donor_id = donor_result.data[0]["id"]

    # Get their most recent listing
    listing_result = (
        supabase.table("food_listings")
        .select("*")
        .eq("donor_id", donor_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    if not listing_result.data:
        return None

    return listing_result.data[0]


@router.post("/whatsapp")
async def whatsapp_inbound(request: Request):
    """
    Twilio WhatsApp inbound webhook.
    Parses the message and responds with:
    - SURPLUS/FOOD keywords → intake form link
    - STATUS keyword → most recent pickup status
    - Everything else → help text
    """
    form_data = await request.form()
    body = (form_data.get("Body", "") or "").strip().upper()
    from_number = form_data.get("From", "") or ""
    phone = from_number.replace("whatsapp:", "")

    if "SURPLUS" in body or "FOOD" in body:
        link = f"{FRONTEND_URL}/donor/new-listing?phone={phone}"
        reply = (
            f"Great! Fill in your surplus food details here (takes 60 seconds):\n"
            f"{link}\n\n"
            "Your food will be collected same day by a verified runner."
        )

    elif "STATUS" in body:
        listing = await get_latest_listing_by_phone(phone)
        if listing:
            reply = (
                f"Your last listing ({listing['food_type']}) is currently: "
                f"*{listing['status'].upper()}*\n"
                f"Submitted at: {listing['created_at']}"
            )
        else:
            reply = "No active listings found for this number. Send SURPLUS to report available food."

    else:
        reply = (
            "Welcome to *FoodBridge* 🌿\n\n"
            "Reply with:\n"
            "• *SURPLUS* — to report available food\n"
            "• *STATUS* — to check your last pickup\n\n"
            "Questions? Contact your zone coordinator."
        )

    # Return TwiML XML response
    twiml = f'<?xml version="1.0"?><Response><Message>{reply}</Message></Response>'
    return Response(content=twiml, media_type="text/xml")
