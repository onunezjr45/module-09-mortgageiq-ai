"""Streamlit UI regression using the actual widgets and a mocked HTTP adapter."""
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from pathlib import Path
from api_client import Client

def fake_request(self, method, path, payload=None):
    if path == "/auth/login":
        return {"access_token": "synthetic-test-token"}
    if path == "/dashboard":
        return {"borrower_count": 1, "loan_count": 1, "total_amount_dollars": 250000,
                "stages": {"new": 1, "processing": 0, "review": 0, "closed": 0, "withdrawn": 0}}
    if path == "/loans":
        return [{"id": 1, "borrower_id": 1, "amount_dollars": 250000, "purpose": "purchase", "stage": "new"}]
    if path == "/borrowers":
        return [{"id": 1, "alias": "Synthetic"}]
    if path == "/knowledge/stats":
        return {"documents": 6, "chunks": 18, "model": "mock"}
    raise AssertionError(path)

def test_login_and_four_workspace_pages():
    """Exercise authentication UI and each workspace page without live services."""
    with patch.object(Client, "request", fake_request):
        at = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()
        assert not at.exception
        assert at.title[0].value == "MortgageIQ AI"
        at.text_input[0].set_value("demo")
        at.text_input[1].set_value("Synthetic_password")
        at.button[0].click().run()
        assert not at.exception
        assert at.title[0].value == "Overview"
        assert len(at.metric) == 3
        for page in ["Pipeline", "Calculator", "Knowledge assistant"]:
            at.radio[0].set_value(page).run()
            assert not at.exception
            assert at.title[0].value == page
