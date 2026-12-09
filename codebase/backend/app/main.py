"""FastAPI entry point. Run from codebase/backend:  uvicorn app.main:app --reload --port 8000
Routers are added phase by phase (see requirements/phases/)."""
from fastapi import FastAPI

app = FastAPI(title="MarketLane Campaign Lab")
