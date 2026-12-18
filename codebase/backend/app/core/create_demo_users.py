"""Create the four demo users, one per role. Passwords come from codebase/.env, never from code.

Run from codebase/backend:  .venv\\Scripts\\python -m app.core.create_demo_users
Running it again updates the passwords; it never makes duplicates.
"""
# text() marks a string as SQL
from sqlalchemy import text

# Hashes the passwords
from app.core.passwords import hash_password
# The role names
from app.core.security import Role
# The passwords from .env
from app.core.config import settings
# The shared database connection
from app.db.session import engine

# Each demo user is named after their role
DEMO_USERS = [role.value for role in (Role.VIEWER, Role.ANALYST, Role.MANAGER, Role.APPROVER)]
# A password shorter than this is refused
MIN_LENGTH = 8


def create_users(conn, passwords: dict[str, str]) -> list[str]:
    """Insert or update the demo users on this connection."""
    for username in DEMO_USERS:
        # Check every password first, naming the user but never showing the password
        if len(passwords.get(username, "")) < MIN_LENGTH:
            raise ValueError(f"The password for '{username}' must be at least {MIN_LENGTH} characters")
    for username in DEMO_USERS:
        # Add the user, or update the password and the time if the user already exists
        conn.execute(text(
            "INSERT INTO public.app_users (username, role, password_hash) VALUES (:u, :u, :h) "
            "ON CONFLICT (username) DO UPDATE SET password_hash = EXCLUDED.password_hash, updated_at = now()"),
            {"u": username, "h": hash_password(passwords[username])})
    return DEMO_USERS


if __name__ == "__main__":
    # The four passwords, as set in codebase/.env
    passwords = {name: getattr(settings, f"demo_{name}_password") for name in DEMO_USERS}
    missing = [f"DEMO_{name.upper()}_PASSWORD" for name, value in passwords.items() if not value]
    if missing:
        raise SystemExit("Add these to codebase/.env first: " + ", ".join(missing))
    # One transaction: all four users or none
    with engine.begin() as conn:
        create_users(conn, passwords)
    print("Users ready:", ", ".join(DEMO_USERS))
