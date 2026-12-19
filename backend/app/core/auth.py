"""Supabase JWT verification.

The frontend signs users in with Supabase Auth and sends the access token as
`Authorization: Bearer <token>`. We verify it here and mirror the user into our
own `users` table the first time we see them.

NOTE: this verifies the legacy HS256 shared secret. Newer Supabase projects can
use asymmetric signing keys (JWKS); if you enable those, swap the decode step
for PyJWT's PyJWKClient. Nothing else in the app needs to change.
"""
import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.models.tables import User

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Principal:
    id: uuid.UUID
    email: str | None = None


def _decode(token: str, settings: Settings) -> Principal:
    if not settings.supabase_jwt_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication is not configured")
    try:
        claims = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=settings.auth_audience,
            options={"require": ["sub", "exp"]},
        )
        return Principal(id=uuid.UUID(claims["sub"]), email=claims.get("email"))
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_optional_principal(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> Principal | None:
    if creds is None:
        return None
    return _decode(creds.credentials, settings)


def get_principal(principal: Principal | None = Depends(get_optional_principal)) -> Principal:
    if principal is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


def get_current_user(
    principal: Principal = Depends(get_principal), db: Session = Depends(get_db)
) -> User:
    """Authenticated user, created in our own table on first sight."""
    user = db.get(User, principal.id)
    if user is None:
        user = User(id=principal.id, email=principal.email)
        db.add(user)
        db.commit()
    return user
