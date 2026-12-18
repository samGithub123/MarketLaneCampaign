"""Shared dependencies for routes."""
# The shared database connection
from app.db.session import engine


def get_conn():
    """A database connection for reading during one request."""
    with engine.connect() as conn:
        yield conn


def get_tx():
    """A database connection whose changes are saved only if the request succeeds."""
    # begin() saves on success and undoes everything if the request raises an error
    with engine.begin() as conn:
        yield conn
