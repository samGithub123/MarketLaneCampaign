"""Login tokens and role checks. The server decides what a user may do, never the browser.

Phase 1 placeholder: there is no user table or login page yet (Phase 3).
"""
# Date and time tools, for token expiry
from datetime import datetime, timedelta, timezone
# Enum: a fixed list of allowed values
from enum import Enum

# PyJWT: creates and checks signed tokens
import jwt
# FastAPI helpers: dependencies, errors and status codes
from fastapi import Depends, HTTPException, status
# Reads the "Authorization: Bearer <token>" header of a request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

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


# Make a signed token for a user and role
def create_token(user_id: str, role: Role) -> str:
    # Expiry = now (UTC) plus the configured minutes
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    # What the token says: who (sub), their role, and when it expires (exp)
    claims = {"sub": user_id, "role": role.value, "exp": expires}
    # Sign it with the secret so it cannot be altered
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


# Find out who is calling, from the token on the request
def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    # No token was sent
    if credentials is None:
        # Answer 401: not logged in
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    # Try to read the token
    try:
        # Check the signature and expiry, then open the contents
        claims = jwt.decode(credentials.credentials, settings.jwt_secret,
                            # Accept only the configured signing method
                            algorithms=[settings.jwt_algorithm])
        # Give back the user ID and role
        return {"user_id": claims["sub"], "role": Role(claims["role"])}
    # Bad signature, expired, missing field or unknown role
    except (jwt.PyJWTError, KeyError, ValueError):
        # Answer 401: token not accepted
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")


# Build a check that lets only the listed roles through
def require_roles(*allowed: Role):
    """Use on every route that changes something. Phase 3 also logs refusals to audit.trace_log."""

    # The check itself; it first identifies the caller
    def check(user: dict = Depends(current_user)) -> dict:
        # The caller's role is not on the list
        if user["role"] not in allowed:
            # Answer 403: logged in but not allowed
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role may not do this")
        # Allowed: pass the user on to the route
        return user

    # Hand the check back to the route that asked for it
    return check
