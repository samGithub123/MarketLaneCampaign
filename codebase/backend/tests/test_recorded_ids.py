"""A fresh database must recreate the submitted experiments, so the lab setup reuses the recorded campaign IDs."""
from contextlib import contextmanager

from fastapi.testclient import TestClient

from tests.conftest import clean_slate
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_experiments_api import remove_experiment_audit_rows  # noqa: F401

from app.db.deps import get_conn, get_tx
from app.main import app
from app.modules.simulation import setup_experiments
from app.routers import campaigns


def test_setup_uses_the_recorded_campaign_ids(conn):
    clean_slate(conn)

    @contextmanager
    def reader():
        yield conn

    app.dependency_overrides[get_tx] = app.dependency_overrides[get_conn] = lambda: conn
    try:
        made = setup_experiments.ensure_experiment(TestClient(app), 4, reader)
    finally:
        app.dependency_overrides.clear()
    assert made == "EXP-CMP-6e8277c7"
    # Campaigns made by people afterwards get random IDs again
    assert campaigns.new_campaign_id() != "CMP-6e8277c7"
