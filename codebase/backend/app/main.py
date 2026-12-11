"""FastAPI entry point. Run from codebase/backend:  uvicorn app.main:app --reload --port 8000"""
from fastapi import FastAPI

from app.routers import health

app = FastAPI(title="MarketLane Campaign Lab")
app.include_router(health.router)