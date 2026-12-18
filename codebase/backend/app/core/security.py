"""Login tokens and role checks. The server decides what a user may do, never the browser.

Every refusal is written to audit.trace_log with a trace ID, which is also shown to the caller.
"""
# Date and time tools, for token expiry
from datetime import datetime, timedelta, timezone
# Enum: a fixed list of allowed values
from enum import Enum

# PyJWT: creates and checks signed tokens
import jwt
# FastAPI helpers: dependencies, errors, the request and status codes
from fastapi import Depends, HTTPException, Request, status
# Reads the "Authorization: Bearer <token>" header of a request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Writes the refusal to the audit log
from app.core.audit import record
# Secret, algorithm and lifetime come from the settings
from app.core.config import settings


# The only roles a user can have
class Role(str, Enum):
    VIEWER = "viewer"      # reads and asks questions only
    ANALYST = "analyst"    # drafts and analyses
    MANAGER = "manager"    # creates campaigns and experiments
    APPROVER = "approver"  # approves campaigns and rollouts


# Token reader; with auto_error=False we send our own error when it is missing
bearer = HTTPBearer(auto_error=False)


def create_token(user_id: str, role: Role) -> str:
    # Expiry = now (UTC) plus the configured minutes
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    # What the token says: who (sub), their role, and when it expires (exp)
    claims = {"sub": user_id, "role": role.value, "exp": expires}
    # Sign it with the secret so it cannot be altered
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def refuse(request: Request, code: int, message: str, reason: str, user: dict | None = None):
    """Log the refusal, then answer with an error that includes the trace ID."""
    trace_id = record(
        action=f"{request.method} {request.url.path}", outcome="BLOCKED", reason_code=reason,
        actor_id=user["user_id"] if user else None, actor_role=user["role"].value if user else None)
    raise HTTPException(code, f"{message} (trace {trace_id})")


def current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    # Find out who is calling, from the token on the request
    if credentials is None:
        # No token was sent
        refuse(request, status.HTTP_401_UNAUTHORIZED, "Not logged in", "NOT_LOGGED_IN")
    try:
        # Check the signature and expiry, then open the contents
        claims = jwt.decode(credentials.credentials, settings.jwt_secret,
                            algorithms=[settings.jwt_algorithm])
        # Give back the user ID and role
        return {"user_id": claims["sub"], "role": Role(claims["role"])}
    except (jwt.PyJWTError, KeyError, ValueError):
        # Bad signature, expired, missing field or unknown role
        refuse(request, status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", "INVALID_TOKEN")


def require_roles(*allowed: Role):
    """Use on every route that changes something."""

    # The check itself; it first identifies the caller
    def check(request: Request, user: dict = Depends(current_user)) -> dict:
        # The caller's role is not on the list
        if user["role"] not in allowed:
            refuse(request, status.HTTP_403_FORBIDDEN, "Your role may not do this", "ROLE_NOT_ALLOWED", user)
        # Allowed: pass the user on to the route
        return user

    # Hand the check back to the route that asked for it
    return check
