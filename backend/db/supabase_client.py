import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY: str = os.getenv("SUPABASE_SERVICE_KEY", "")

# Fallback to dummy values if unconfigured or placeholders to prevent startup crashes
if not SUPABASE_URL or SUPABASE_URL == "your_supabase_project_url" or not SUPABASE_URL.startswith("http"):
    SUPABASE_URL = "https://dummy.supabase.co"

if not SUPABASE_SERVICE_KEY or SUPABASE_SERVICE_KEY == "your_service_role_key":
    SUPABASE_SERVICE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy"


def get_supabase() -> Client:
    """Initialize and return a Supabase client using the service role key."""
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


# Singleton client instance
supabase: Client = get_supabase()
