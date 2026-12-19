"""The only part of the project that is put on the internet: the recipient link pages.

Run from codebase/backend:  uvicorn app.public_main:app --port 8001
The main API (port 8000), with its logins and campaign data, stays on this computer.
"""
# The web framework
from fastapi import FastAPI

# The recipient link pages
from app.routers import public_links

# No automatic documentation pages on a public server
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(public_links.router)
