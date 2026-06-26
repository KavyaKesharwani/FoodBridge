"""
FoodBridge — WhatsApp notification service via Twilio.

All sends are async background tasks so they never block HTTP responses.
Gracefully degrades if Twilio credentials are not configured (logs instead).
"""

import os
import logging
from twilio.rest import Client

logger = logging.getLogger("foodbridge.whatsapp")

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")


def _get_twilio_client() -> Client | None:
    """Return Twilio client or None if credentials are missing."""
    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN:
        logger.warning("Twilio credentials not set — WhatsApp messages will be logged only.")
        return None
    return Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


def send_whatsapp(to_phone: str, message: str) -> bool:
    """
    Send a WhatsApp message via Twilio.
    Returns True if sent, False if skipped/failed.
    """
    client = _get_twilio_client()
    if not client:
        logger.info(f"[WhatsApp → {to_phone}] {message}")
        return False
    try:
        to_wa = f"whatsapp:{to_phone}" if not to_phone.startswith("whatsapp:") else to_phone
        client.messages.create(
            body=message,
            from_=TWILIO_WHATSAPP_FROM,
            to=to_wa,
        )
        logger.info(f"WhatsApp sent to {to_phone}")
        return True
    except Exception as e:
        logger.error(f"Failed to send WhatsApp to {to_phone}: {e}")
        return False


def notify_donor_runner_assigned(donor_phone: str, runner_name: str, runner_phone: str) -> bool:
    """Notify donor that a runner has been assigned to their pickup."""
    message = (
        "✅ FoodBridge: A runner has been assigned for your surplus food pickup.\n"
        f"Runner: {runner_name} ({runner_phone})\n"
        "They will collect within your stated pickup window. Thank you for your contribution!"
    )
    return send_whatsapp(donor_phone, message)


def notify_runner_new_pickup(
    runner_phone: str,
    donor_name: str,
    donor_address: str,
    food_type: str,
    quantity_meals: int,
    ready_time: str,
    receiver_name: str,
    receiver_address: str,
) -> bool:
    """Notify runner about a new pickup assignment with full details."""
    message = (
        "🚴 FoodBridge: You have a new pickup assignment!\n"
        f"Donor: {donor_name}\n"
        f"Address: {donor_address}\n"
        f"Food: {food_type} ({quantity_meals} meals)\n"
        f"Ready at: {ready_time}\n"
        f"Deliver to: {receiver_name}, {receiver_address}\n"
        f"Log in to update your status: {FRONTEND_URL}/my-pickups"
    )
    return send_whatsapp(runner_phone, message)


def notify_donor_delivered(
    donor_phone: str, meals_delivered: int, receiver_name: str
) -> bool:
    """Notify donor that their food has been successfully delivered."""
    message = (
        "🎉 FoodBridge: Your surplus food has been delivered!\n"
        f"{meals_delivered} meals reached {receiver_name}.\n"
        "Thank you for making this happen. See you next time."
    )
    return send_whatsapp(donor_phone, message)
