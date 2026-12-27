"""Streamlit UI regression using the actual widgets and a mocked HTTP adapter."""
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from pathlib import Path
from api_client import Client, APIError
import requests
import pytest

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
    if path == "/follow-ups":
        return []
    if path == "/calculator":
        assert method == "POST"
        assert payload == {"principal": 250000.0, "annual_rate_percent": 6.0, "years": 30}
        return {"monthly_principal_interest": 1498.88, "total_interest": 289595.47,
                "note": "Illustrative calculation only."}
    if path == "/knowledge/stats":
        return {"documents": 10, "chunks": 22, "model": "mock"}
    raise AssertionError(path)

def test_login_and_six_workspace_pages():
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
        assert len(at.metric) == 4
        for page in ["Contacts", "Pipeline", "Follow-ups", "Calculator", "Knowledge assistant"]:
            at.radio(key="workspace_nav").set_value(page).run()
            assert not at.exception
            assert at.title[0].value == page


def test_calculator_submit_and_rerun():
    """Submitting the form must store the result without mutating widget state."""
    with patch.object(Client, "request", fake_request):
        at = AppTest.from_file(str(Path(__file__).with_name("app.py")))
        at.session_state["token"] = "synthetic-test-token"
        at.session_state["username"] = "demo"
        at.run()
        at.radio(key="workspace_nav").set_value("Calculator").run()
        assert not at.exception
        next(b for b in at.button if b.label == "Calculate").click().run()
        assert not at.exception
        assert [m.value for m in at.metric] == ["$1,498.88", "$289,595.47"]
        at.run()
        assert not at.exception
        assert [m.value for m in at.metric] == ["$1,498.88", "$289,595.47"]
        next(b for b in at.button if b.label == "Calculate").click().run()
        assert not at.exception
        assert len(at.metric) == 2


def test_follow_up_create_in_ui():
    """A schedule submission reaches the backend with the selected contact and due date."""
    calls = []
    def adapter(self, method, path, payload=None):
        if method == "POST" and path == "/follow-ups":
            calls.append(payload)
            return {"id": 1, "completed": False, **payload}
        if method == "GET" and path == "/follow-ups":
            return [{"id": 1, "completed": False, **p} for p in calls]
        return fake_request(self, method, path, payload)
    with patch.object(Client, "request", adapter):
        at = AppTest.from_file(str(Path(__file__).with_name("app.py")))
        at.session_state["token"] = "synthetic-test-token"
        at.run()
        at.radio(key="workspace_nav").set_value("Follow-ups").run()
        at.text_input[0].set_value("Demo callback")
        next(b for b in at.button if b.label == "Schedule follow-up").click().run()
        assert not at.exception
        assert calls[0]["borrower_id"] == 1 and calls[0]["title"] == "Demo callback"
        assert any(b.label == "Mark complete" for b in at.button)


@pytest.mark.parametrize("error,message", [
    (requests.ConnectionError("offline"), "Backend unavailable"),
    (requests.Timeout("slow model"), "Request timed out"),
])
def test_adapter_network_failures(error, message):
    """Expected network problems become readable messages, not raw stack traces."""
    with patch("api_client.requests.request", side_effect=error):
        with pytest.raises(APIError, match=message):
            Client("http://backend:8000").request("GET", "/health")

@pytest.mark.parametrize("status,message", [
    (401, "Invalid credentials"), (422, "Check the input fields"),
    (503, "Knowledge service unavailable"),
])
def test_adapter_http_failures(status, message):
    """HTTP errors remain safe even if an upstream service returns non-JSON."""
    response = requests.Response()
    response.status_code = status
    response._content = b"<html>Internal error details</html>"
    with patch("api_client.requests.request", return_value=response):
        with pytest.raises(APIError, match=message):
            Client("http://backend:8000").request("POST", "/test")

def test_invalid_login_visible_in_ui():
    """A rejected login does not crash Streamlit or create an authenticated session."""
    with patch.object(Client, "request", side_effect=APIError("401: Invalid credentials.")):
        at = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()
        at.text_input[0].set_value("demo")
        at.text_input[1].set_value("Synthetic_wrong_password")
        next(b for b in at.button if b.label == "Sign in").click().run()
        assert not at.exception
        assert any("Invalid credentials" in e.value for e in at.error)
        with pytest.raises(KeyError):
            _ = at.session_state["token"]

def test_backend_offline_visible_in_ui():
    """Dashboard shows backend failure without an uncaught exception."""
    with patch.object(Client, "request", side_effect=APIError("Backend unavailable. Check Docker.")):
        at = AppTest.from_file(str(Path(__file__).with_name("app.py")))
        at.session_state["token"] = "synthetic-test-token"
        at.run()
        assert not at.exception
        assert any("Backend unavailable" in e.value for e in at.error)
