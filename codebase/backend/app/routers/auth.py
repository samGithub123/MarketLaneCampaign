"""Sign in, and find out who you are signed in as."""
# APIRouter groups routes; Depends and HTTPException are FastAPI helpers
from fastapi import APIRouter, Depends, HTTPException
# Describes the JSON a request must contain
from pydantic import BaseModel
# text() marks a string as SQL
from sqlalchemy import text

# Writes the sign-in result to the audit log
from app.core.audit import record
# Checks a password against its stored hash
from app.core.passwords import hash_password, verify_password
# Role list, token maker and the "who is calling" check
from app.core.security import Role, create_token, current_user
# A database connection for the request
from app.db.deps import get_conn

# A group of routes under /auth
router = APIRouter(prefix="/auth", tags=["auth"])
# Checked when the username does not exist, so a wrong username takes as long as a wrong password
UNKNOWN_USER_HASH = hash_password("not-a-real-password")


# The JSON the browser sends to sign in
class LoginRequest(BaseModel):
    username: str
    password: str


# Answer POST /auth/login
@router.post("/login")
def login(body: LoginRequest, conn=Depends(get_conn)):
    # Look the user up
    user = conn.execute(text("SELECT username, role, password_hash FROM public.app_users WHERE username = :u"),
                        {"u": body.username}).first()
    # Always check a hash, even for an unknown user
    correct = verify_password(body.password, user.password_hash if user else UNKNOWN_USER_HASH)
    if user is None or not correct:
        # Log it without the attempted name or password, then give one message for both cases
        trace_id = record("LOGIN", "BLOCKED", reason_code="INVALID_CREDENTIALS")
        raise HTTPException(401, f"Wrong username or password (trace {trace_id})")
    # Success: log it, then hand over a signed token
    trace_id = record("LOGIN", "ALLOWED", actor_id=user.username, actor_role=user.role)
    return {"access_token": create_token(user.username, Role(user.role)), "token_type": "bearer",
            "role": user.role, "trace_id": trace_id}


# Answer GET /auth/me
@router.get("/me")
def me(user: dict = Depends(current_user)):
    # Show who the token belongs to
    return {"user_id": user["user_id"], "role": user["role"].value}
