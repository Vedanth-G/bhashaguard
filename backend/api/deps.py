"""Shared FastAPI dependencies (authentication, etc.) for BhashaGuard."""

from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, status

from backend.config import settings


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    """Enforce BHASHAGUARD_API_KEY when configured.

    - If ``BHASHAGUARD_API_KEY`` is unset/empty, local demo mode remains open.
    - If configured, clients must pass a matching ``X-API-Key`` header or
      ``Authorization: Bearer <key>`` token (constant-time comparison).
    """
    expected = settings.bhashaguard_api_key.strip()
    if not expected:
        return

    provided = (x_api_key or "").strip()
    if not provided and authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            provided = parts[1].strip()

    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key. Provide X-API-Key or Authorization: Bearer <key>.",
            headers={"WWW-Authenticate": "Bearer"},
        )
