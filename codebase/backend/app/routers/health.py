# APIRouter groups routes; HTTPException sends an error response
from fastapi import APIRouter, HTTPException
# text() marks a string as SQL
from sqlalchemy import text
# The base class of database errors
from sqlalchemy.exc import SQLAlchemyError

# The database connection
from app.db.session import engine

# A group of routes, listed under "health" in the API docs
router = APIRouter(tags=["health"])


# Answer GET /health
@router.get("/health")
# The function that runs for that request
def health():
    # Try to reach the database
    try:
        # Open a connection
        with engine.connect() as conn:
            # Run the simplest possible query
            conn.execute(text("SELECT 1"))
    # The database did not answer
    except SQLAlchemyError:
        # Reply 503: service unavailable
        raise HTTPException(status_code=503, detail="database unreachable")
    # Otherwise report that all is well
    return {"status": "ok", "database": "connected"}