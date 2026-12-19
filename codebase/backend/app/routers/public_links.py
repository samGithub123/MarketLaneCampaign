"""The pages a recipient sees after opening a link from an email."""
# The web framework's router and database dependency
from fastapi import APIRouter, Depends
# Returns a web page
from fastapi.responses import HTMLResponse

# Writes to the audit log
from app.core.audit import record
# One ID per action
from app.core.trace import new_trace_id
# A connection saved only if the request succeeds
from app.db.deps import get_tx
# The refusal type
from app.modules.campaign_flow import FlowError
# Link checking and actions
from app.modules.delivery import links

router = APIRouter(prefix="/l")

# For each action: page title, explanation, button text, and the message after pressing it
PAGES = {
    "confirm": ("Confirm your email", "Press the button if you agree to receive classroom demonstration emails.",
                "Yes, I agree", "Thank you. Your address is confirmed."),
    "optout": ("Stop these emails", "Press the button to stop all emails from this project. This cannot be undone.",
               "Stop emails", "Done. You will not be emailed again."),
    "click": ("Demonstration offer", "This offer is fictional and cannot be redeemed.",
              "I am interested", "Your interest has been recorded."),
    "checkout": ("Mock checkout", "No purchase or payment is involved.",
                 "Complete mock checkout", "Mock checkout recorded. Nothing was bought."),
}


def page(title: str, message: str, button: str = "", target: str = "", status: int = 200) -> HTMLResponse:
    # A form with one button; nothing personal is shown
    form = f'<form method="post" action="{target}"><button style="font-size:1.1rem;padding:.6rem 1.2rem">{button}</button></form>' if button else ""
    html = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title}</title><body style="font-family:sans-serif;max-width:32rem;margin:3rem auto;padding:0 1rem">'
            f'<p>[Classroom demonstration]</p><h1>{title}</h1><p>{message}</p>{form}</body>')
    # The token is in the address, so do not cache it or pass it to other sites
    return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/{token}", response_class=HTMLResponse)
def show(token: str):
    """Only shows the button: opening a link records nothing."""
    try:
        claims = links.read_token(token)
    except FlowError as error:
        return page("Link problem", error.message, status=error.status)
    title, message, button, _ = PAGES[claims["act"]]
    return page(title, message, button, f"/l/{token}")


@router.post("/{token}", response_class=HTMLResponse)
def press(token: str, conn=Depends(get_tx)):
    trace_id = new_trace_id()
    try:
        claims = links.read_token(token)
        new = links.act(conn, claims, trace_id)
    except FlowError as error:
        record("RECIPIENT_LINK", "BLOCKED", trace_id, reason_code=error.reasons[0], mode="LIVE_TEST", conn=conn)
        return page("Link problem", error.message, status=error.status)
    action = claims["act"]
    record(f"LINK_{action.upper()}", "ALLOWED", trace_id, entity_type="recipient", entity_id=claims["rcp"],
           mode="LIVE_TEST", detail={"send_id": claims.get("snd"), "new": new}, conn=conn)
    title, _, _, done = PAGES[action]
    # After the click, offer the pretend checkout for the same send
    if action == "click":
        next_link = links.make_token("checkout", claims["rcp"], claims["snd"])
        return page(title, done, PAGES["checkout"][2], f"/l/{next_link}")
    return page(title, done)
