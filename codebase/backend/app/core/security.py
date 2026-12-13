"""Login tokens and role checks. The server decides what a user may do, never the browser.

Phase 1 placeholder: there is no user table or login page yet (Phase 3).
"""
from datetime import datetime, timedelta, timezone
from enum import Enum

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings


class Role(str, Enum):
    VIEWER = "viewer"      # reads and asks questions only
    ANALYST = "analyst"    # drafts and analyses
    MANAGER = "manager"    # creates campaigns and experiments
    APPROVER = "approver"  # approves campaigns and rollouts


bearer = HTTPBearer(auto_error=False)


def create_token(user_id: str, role: Role) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    claims = {"sub": user_id, "role": role.value, "exp": expires}
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    try:
        claims = jwt.decode(credentials.credentials, settings.jwt_secret,
                            algorithms=[settings.jwt_algorithm])
        return {"user_id": claims["sub"], "role": Role(claims["role"])}
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")


def require_roles(*allowed: Role):
    """Use on every route that changes something. Phase 3 also logs refusals to audit.trace_log."""

    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role may not do this")
        return user

    return check
