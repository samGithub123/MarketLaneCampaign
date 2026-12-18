"""What the Campaigns page needs from the API: the offer list, and permission to call it from the page."""
# The test framework
import pytest
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient

# The code being tested
from app.core.security import Role, create_token
from app.main import app

client = TestClient(app)


def test_offers_are_listed_for_a_signed_in_user():
    token = create_token("viewer", Role.VIEWER)
    offers = client.get("/offers", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(offers) == 24 and {"offer_id", "discount_cap_inr", "valid_until"} <= set(offers[0])


def test_the_page_on_port_3000_may_call_the_api_but_other_sites_may_not():
    ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
    allowed = client.options("/campaigns", headers={**ask, "Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    refused = client.options("/campaigns", headers={**ask, "Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in refused.headers
