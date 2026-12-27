"""Test actual HTTP contracts, relational isolation, JWTs and RAG guardrails."""
import pytest
from fastapi.testclient import TestClient
from config import Settings
from main import create_app
from rag import grounded_answer, load_chunks, REFUSAL
from security import hash_password, verify_password, token_user, create_token

PASSWORD = "DemoPassword-2026!"

class FakeKB:
    def __init__(self):
        self.indexed = False
        self.down = False
    def health(self):
        return {"chromadb":"up", "ollama":"down" if self.down else "connected", "model":"fake"}
    def stats(self):
        return {"documents":10 if self.indexed else 0, "chunks":22 if self.indexed else 0, "model":"fake"}
    def index(self):
        self.indexed = True
        return self.stats()
    def ask(self, q):
        if self.down:
            raise ConnectionError("fake")
        if self.indexed and q == "What is an FHA loan?":
            chunks = [c for c in load_chunks() if c["source"] == "07_fha_loans.txt"]
            source = {"text": chunks[0]["text"], "source_file": chunks[0]["source"],
                      "chunk_index": chunks[0]["index"], "distance": 0.2}
            return grounded_answer(q, [source], 0.55, lambda _: "An FHA loan is insured by the Federal Housing Administration. [S1]")
        return grounded_answer(q, [], 0.55, None)

@pytest.fixture
def api(tmp_path):
    kb = FakeKB()
    with TestClient(create_app(Settings(data_dir=tmp_path),kb)) as client:
        yield client,kb

def account(client, name="demo_user"):
    assert client.post("/auth/register", json={"username":name,"password":PASSWORD}).status_code == 201
    result = client.post("/auth/login",json={"username":name,"password":PASSWORD})
    assert result.status_code == 200
    return {"Authorization":"Bearer " + result.json()["access_token"]}

def borrower(c, h):
    r = c.post("/borrowers",headers=h,json={"alias":"Synthetic A"})
    assert r.status_code == 201
    return r.json()["id"]

def loan(c,h,bid):
    r=c.post("/loans",headers=h,json={"borrower_id":bid,"amount_dollars":250000,"purpose":"purchase"})
    assert r.status_code==201
    return r.json()["id"]

def test_root(api):
    assert api[0].get("/").status_code == 200

def test_health(api):
    assert api[0].get("/health").json()["status"] == "ok"

def test_degraded_health(api):
    api[1].down=True
    assert api[0].get("/health").status_code==503

def test_register_no_password_leak(api):
    r=api[0].post("/auth/register",json={"username":"user","password":PASSWORD})
    assert r.status_code==201 and "password_hash" not in r.json()

def test_duplicate_user_casefold(api):
    c,_=api
    account(c,"demo")
    assert c.post("/auth/register",json={"username":"DEMO","password":PASSWORD}).status_code==409

def test_weak_password_rejected(api):
    assert api[0].post("/auth/register",json={"username":"demo","password":"weak"}).status_code==422

def test_wrong_password(api):
    c,_=api
    account(c)
    assert c.post("/auth/login",json={"username":"demo_user","password":"IncorrectPass123"}).status_code==401

def test_missing_token(api):
    assert api[0].get("/loans").status_code==401

def test_invalid_token(api):
    assert api[0].get("/me",headers={"Authorization":"Bearer invalid"}).status_code==401

def test_me(api):
    c,_=api; h=account(c)
    assert c.get("/me",headers=h).json()["username"]=="demo_user"

def test_blank_alias(api):
    c,_=api; h=account(c)
    assert c.post("/borrowers",headers=h,json={"alias":"  "}).status_code==422

def test_borrower_isolation(api):
    c,_=api; a=account(c,"alice"); b=account(c,"bobby")
    borrower(c,a)
    assert c.get("/borrowers",headers=b).json()==[]

def test_loan_crud(api):
    c,_=api; h=account(c); lid=loan(c,h,borrower(c,h))
    assert c.patch(f"/loans/{lid}",headers=h,json={"stage":"review"}).json()["stage"]=="review"
    assert c.get("/dashboard",headers=h).json()["total_amount_dollars"]==250000
    assert c.delete(f"/loans/{lid}",headers=h).status_code==204
    assert c.get("/loans",headers=h).json()==[]

def test_loan_foreign_ownership(api):
    c,_=api; a=account(c,"alice"); b=account(c,"bobby"); bid=borrower(c,a)
    assert c.post("/loans",headers=b,json={"borrower_id":bid,"amount_dollars":250000,"purpose":"purchase"}).status_code==404

def test_cross_account_loan_read_update_delete(api):
    c,_=api; a=account(c,"alice"); b=account(c,"bobby"); lid=loan(c,a,borrower(c,a))
    assert c.get("/loans",headers=b).json()==[]
    assert c.patch(f"/loans/{lid}",headers=b,json={"stage":"closed"}).status_code==404
    assert c.delete(f"/loans/{lid}",headers=b).status_code==404

def test_invalid_loan_amount(api):
    c,_=api; h=account(c)
    assert c.post("/loans",headers=h,json={"borrower_id":borrower(c,h),"amount_dollars":-1,"purpose":"purchase"}).status_code==422

def test_dashboard_isolated(api):
    c,_=api; a=account(c,"alice"); b=account(c,"bobby"); loan(c,a,borrower(c,a))
    assert c.get("/dashboard",headers=b).json()["loan_count"]==0

def test_payment_math(api):
    c,_=api; h=account(c)
    r=c.post("/calculator",headers=h,json={"principal":250000,"annual_rate_percent":6,"years":30})
    assert r.json()["monthly_principal_interest"]==1498.88

def test_zero_rate(api):
    c,_=api; h=account(c)
    assert c.post("/calculator",headers=h,json={"principal":12000,"annual_rate_percent":0,"years":1}).json()["monthly_principal_interest"]==1000

def test_bad_payment_input(api):
    c,_=api; h=account(c)
    assert c.post("/calculator",headers=h,json={"principal":10000,"annual_rate_percent":-1,"years":1}).status_code==422

def test_index_requires_auth(api):
    assert api[0].post("/knowledge/index").status_code==401

def test_index_and_stats(api):
    c,_=api; h=account(c)
    assert c.post("/knowledge/index",headers=h).json()["chunks"]==22
    assert c.get("/knowledge/stats",headers=h).json()["documents"]==10

def test_no_context_response(api):
    c,_=api; h=account(c)
    assert c.post("/knowledge/ask",headers=h,json={"question":"unrelated"}).json()["answer"]==REFUSAL

def test_model_unavailable(api):
    c,k=api; h=account(c); k.down=True
    assert c.post("/knowledge/ask",headers=h,json={"question":"principal"}).status_code==503

def test_empty_question(api):
    c,_=api; h=account(c)
    assert c.post("/knowledge/ask",headers=h,json={"question":" "}).status_code==422

def test_threshold_does_not_call_model():
    assert grounded_answer("x",[{"distance":0.8}],.55,lambda _: pytest.fail("Must not generate"))["sources"]==[]

def sample_source():
    return {"text":"Principal is borrowed amount.","source_file":"notes.txt","chunk_index":1,"distance":0.2}

def test_valid_citation():
    assert grounded_answer("What is principal?",[sample_source()],.55,lambda _: "Principal is borrowed amount. [S1]")["confidence"]=="high"

def test_invalid_citation_refuses():
    assert grounded_answer("x",[sample_source()],.55,lambda _: "Unsupported. [S9]")["answer"]==REFUSAL

def test_missing_citation_refuses():
    assert grounded_answer("x",[sample_source()],.55,lambda _: "Unsupported.")["answer"]==REFUSAL

def test_password_hash_salt():
    a=hash_password(PASSWORD); b=hash_password(PASSWORD)
    assert a!=b and PASSWORD not in a and verify_password(PASSWORD,a) and not verify_password("wrong",a)

def test_token_signature():
    key="a"*48
    token=create_token(3,key)
    assert token_user(token,key)==3
    with pytest.raises(ValueError):
        token_user(token,"b"*48)

def test_corpus_metadata():
    chunks=load_chunks()
    assert len(chunks)==22 and len({c["id"] for c in chunks})==22


def test_follow_up_lifecycle(api):
    c,_=api; h=account(c); bid=borrower(c,h)
    r=c.post("/follow-ups",headers=h,json={"borrower_id":bid,"title":"Demo callback","due_date":"2027-01-05"})
    assert r.status_code==201 and r.json()["completed"] is False
    tid=r.json()["id"]
    assert c.get("/follow-ups",headers=h).json()[0]["id"]==tid
    assert c.patch(f"/follow-ups/{tid}",headers=h,json={"completed":True}).json()["completed"] is True
    assert c.patch(f"/follow-ups/{tid}",headers=h,json={"completed":False}).json()["completed"] is False
    assert c.delete(f"/follow-ups/{tid}",headers=h).status_code==204
    assert c.get("/follow-ups",headers=h).json()==[]

def test_follow_up_account_isolation(api):
    c,_=api; a=account(c,"alice"); b=account(c,"bobby"); bid=borrower(c,a)
    payload={"borrower_id":bid,"title":"Demo callback","due_date":"2027-01-05"}
    tid=c.post("/follow-ups",headers=a,json=payload).json()["id"]
    assert c.get("/follow-ups",headers=b).json()==[]
    assert c.post("/follow-ups",headers=b,json=payload).status_code==404
    assert c.patch(f"/follow-ups/{tid}",headers=b,json={"completed":True}).status_code==404
    assert c.delete(f"/follow-ups/{tid}",headers=b).status_code==404
    assert c.get("/follow-ups").status_code==401

def test_follow_up_validation(api):
    c,_=api; h=account(c); bid=borrower(c,h)
    assert c.post("/follow-ups",headers=h,json={"borrower_id":bid,"title":" ","due_date":"2027-01-05"}).status_code==422
    assert c.post("/follow-ups",headers=h,json={"borrower_id":bid,"title":"Demo","due_date":"not-a-date"}).status_code==422

def test_mortgage_program_reference_notes():
    """Core loan types have their own focused, source-linked reference passages."""
    chunks = {c["source"]: c["text"] for c in load_chunks()}
    for file, term in [
        ("07_fha_loans.txt", "Federal Housing Administration"),
        ("08_va_loans.txt", "Department of Veterans Affairs"),
        ("09_usda_loans.txt", "Department of Agriculture"),
        ("10_conventional_loans.txt", "conventional mortgage"),
    ]:
        assert term in chunks[file]
        assert "https://" in chunks[file]


def test_validation_does_not_echo_sensitive_input(api):
    """Invalid credentials return useful field locations without exposing input."""
    c,_=api
    weak = "DummyShort1"
    for path in ("/auth/register", "/auth/login"):
        response = c.post(path, json={"username":"demo", "password":weak})
        assert response.status_code == 422
        assert weak not in response.text
        assert any(x["loc"][-1] == "password" for x in response.json()["detail"])
        assert all("input" not in x and "ctx" not in x for x in response.json()["detail"])

def test_rag_endpoint_with_grounded_sources(api):
    """A deterministic mocked generator exercises the real API response contract."""
    c,_=api; h=account(c)
    assert c.post("/knowledge/index",headers=h).status_code == 200
    r=c.post("/knowledge/ask",headers=h,json={"question":"What is an FHA loan?"})
    assert r.status_code == 200
    data=r.json()
    assert "[S1]" in data["answer"] and data["confidence"] == "high"
    assert data["sources"][0]["source_file"] == "07_fha_loans.txt"

def test_status_response_models(api):
    """Both public status routes declare and return structured response models."""
    c,_=api
    schema=c.get("/openapi.json").json()
    assert "RootView" in schema["components"]["schemas"]
    assert "HealthView" in schema["components"]["schemas"]
    assert c.get("/").json()["status"] == "running"
    assert c.get("/health").json()["database"] == "up"
