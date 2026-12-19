"""FastAPI entry point. Run from codebase/backend:  uvicorn app.main:app --reload --port 8000"""
# The web framework
from fastapi import FastAPI
# Lets the web page on another port call this API
from fastapi.middleware.cors import CORSMiddleware

# The files that define the /health, /segments, /auth, /campaigns and /experiments routes
from app.routers import assistant, auth, campaigns, decisions, delivery, experiments, health, segments

# Create the API application
app = FastAPI(title="MarketLane Campaign Lab")
# Only the local web page may call the API from a browser
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
# Add the health route to it
app.include_router(health.router)
# Add the customer groups route
app.include_router(segments.router)
# Add sign-in and who-am-I
app.include_router(auth.router)
# Add the campaign workspace
app.include_router(campaigns.router)
# Add the offer list
app.include_router(campaigns.offers_router)
# Add verdicts and results (before the experiment routes, so /experiments/decisions is not read as an experiment ID)
app.include_router(decisions.router)
# Add the read-only Marketing AI
app.include_router(assistant.router)
# Add the delivery status
app.include_router(delivery.router)
# Add the experiment workspace
app.include_router(experiments.router)
