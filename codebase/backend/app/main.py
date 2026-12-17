"""FastAPI entry point. Run from codebase/backend:  uvicorn app.main:app --reload --port 8000"""
# The web framework
from fastapi import FastAPI

# The files that define the /health and /segments routes
from app.routers import health, segments

# Create the API application
app = FastAPI(title="MarketLane Campaign Lab")
# Add the health route to it
app.include_router(health.router)
# Add the customer groups route
app.include_router(segments.router)
