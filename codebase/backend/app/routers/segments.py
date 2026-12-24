"""Customer groups for the Segments page. Read-only, open to every signed-in role."""
# APIRouter groups routes; Depends and HTTPException are FastAPI helpers
from fastapi import APIRouter, Depends, HTTPException

# The "who is calling" check
from app.core.security import current_user

# Step 5: the saved groups and their names
from app.modules.analytics import profiling

# A group of routes, listed under "segments" in the API docs
router = APIRouter(tags=["segments"])


# Answer GET /segments
@router.get("/segments")
def segments(user: dict = Depends(current_user)):
    # load_groups stops with a message when step 4 has not been run
    try:
        groups = profiling.load_groups()
    except SystemExit as missing:
        # Reply 503 with that message
        raise HTTPException(status_code=503, detail=str(missing))
    # One summary per group, without the example customers
    rows = [{key: value for key, value in row.items() if key != "examples"}
            for row in profiling.profile_rows(groups)]
    return {"cluster_run_id": profiling.NAMED_RUN, "customers": len(groups), "groups": rows}
