"""FastAPI entry point. Run from codebase/backend:  uvicorn app.main:app --reload --port 8000"""
# The web framework
from fastapi import FastAPI

# The file that defines the /health route
from app.routers import health

# Create the API application
app = FastAPI(title="MarketLane Campaign Lab")
# Add the health route to it
app.include_router(health.router)