from typing import Optional, Tuple
from supabase import Client, create_client

from app.core.config import get_settings


def get_supabase_client() -> Optional[Client]:
    """Create and return a Supabase client if credentials are configured."""
    settings = get_settings()
    if not settings.is_supabase_configured:
        return None

    key = settings.supabase_service_role_key.strip() or settings.supabase_anon_key.strip()
    return create_client(settings.supabase_url.strip(), key)


def check_supabase_connection() -> Tuple[str, str]:
    """
    Verify connectivity to Supabase PostgreSQL via PostgREST.

    Returns:
        Tuple of (status, detail) where status is one of:
        'connected', 'not_configured', or 'error'.
    """
    settings = get_settings()
    if not settings.is_supabase_configured:
        return (
            "not_configured",
            "SUPABASE_URL and SUPABASE_ANON_KEY / SUPABASE_SERVICE_ROLE_KEY are not set in backend/.env.",
        )

    try:
        client = get_supabase_client()
        if client is None:
            return ("not_configured", "Supabase client could not be initialized.")

        # Query profiles table (head-like limit 1) to verify PostgREST & DB reachability.
        client.table("profiles").select("id").limit(1).execute()
        return ("connected", "Successfully connected to Supabase PostgreSQL.")
    except Exception as exc:
        return ("error", f"Supabase connection check failed: {str(exc)}")
