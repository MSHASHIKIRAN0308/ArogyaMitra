from dataclasses import dataclass
from typing import Optional
from fastapi import Header, HTTPException, status
from supabase import Client, create_client

from app.core.config import get_settings


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified Supabase user extracted from a Bearer JWT."""

    user_id: str
    email: Optional[str]
    access_token: str


def get_user_supabase_client(access_token: str) -> Client:
    """
    Create a Supabase client scoped to the authenticated user's JWT
    so PostgreSQL Row Level Security (RLS) is strictly enforced.
    """
    settings = get_settings()
    anon_key = settings.supabase_anon_key.strip()
    if not settings.supabase_url.strip() or not anon_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured.",
        )

    client = create_client(settings.supabase_url.strip(), anon_key)
    client.postgrest.auth(access_token)
    return client


def get_optional_authenticated_user(
    authorization: Optional[str] = Header(default=None),
) -> Optional[AuthenticatedUser]:
    """
    Validate an optional Bearer token against Supabase Auth.
    Returns None if no Authorization header is provided.
    Raises 401 if a token is provided but invalid or expired.
    """
    if not authorization:
        return None

    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format.",
        )

    token = parts[1].strip()
    settings = get_settings()
    if not settings.is_supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured.",
        )

    try:
        key = settings.supabase_anon_key.strip() or settings.supabase_service_role_key.strip()
        client = create_client(settings.supabase_url.strip(), key)
        user_response = client.auth.get_user(token)
        if not user_response or not user_response.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session token.",
            )
        return AuthenticatedUser(
            user_id=str(user_response.user.id),
            email=user_response.user.email,
            access_token=token,
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate session credentials.",
        )


def require_authenticated_user(
    authorization: Optional[str] = Header(default=None),
) -> AuthenticatedUser:
    """Enforce mandatory Supabase Bearer JWT authentication."""
    user = get_optional_authenticated_user(authorization=authorization)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user
