"""Live verification of the real running API; leaves only synthetic demo records."""
import json
import secrets
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8002"

def request(path, method="GET", payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE+path, method=method, headers=headers,
                                data=json.dumps(payload).encode() if payload is not None else None)
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r) if r.status != 204 else None

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def main():
    health = request("/health")
    require(health["status"]=="ok", "Wait for model download and service readiness")
    print("PASS: live health",health,flush=True)
    credentials={"username":"smoke_"+secrets.token_hex(4),"password":secrets.token_urlsafe(24)}
    request("/auth/register","POST",credentials)
    token=request("/auth/login","POST",credentials)["access_token"]
    require(request("/me",token=token)["username"]==credentials["username"],"JWT identity mismatch")
    print("PASS: registration and JWT login",flush=True)
    borrower=request("/borrowers","POST",{"alias":"Synthetic Smoke Borrower"},token)
    loan=request("/loans","POST",{"borrower_id":borrower["id"],"amount_dollars":250000,"purpose":"purchase"},token)
    request(f"/loans/{loan['id']}","PATCH",{"stage":"review"},token)
    stats=request("/dashboard",token=token)
    require(stats["loan_count"]==1 and stats["stages"]["review"]==1,"Loan dashboard mismatch")
    print("PASS: real SQLite borrower and loan workflow",stats,flush=True)
    calc=request("/calculator","POST",{"principal":250000,"annual_rate_percent":6,"years":30},token)
    require(calc["monthly_principal_interest"]==1498.88,"Payment formula mismatch")
    print("PASS: illustrative payment calculation",flush=True)
    print("Indexing educational reference notes...",flush=True)
    index=request("/knowledge/index","POST",{},token)
    require(index["documents"]==10 and index["chunks"]==22,"Unexpected corpus")
    print("PASS: live ChromaDB index",index,flush=True)
    answer=request("/knowledge/ask","POST",{"question":"What is the principal of a loan?"},token)
    print("Live RAG response:",json.dumps(answer,indent=2),flush=True)
    require(bool(answer["sources"]),"No evidence retrieved")
    if answer["confidence"]=="low":
        print("WARNING: model refused or failed citation validation. Inspect sources and try in the UI.")
    else:
        print("PASS: response with retrieved evidence and validated citation labels. Verify factual grounding manually.")
    fha=request("/knowledge/ask","POST",{"question":"What is an FHA loan?"},token)
    print("FHA response:",json.dumps(fha,indent=2),flush=True)
    require(any(s["source_file"]=="07_fha_loans.txt" for s in fha["sources"]), "FHA reference missing from retrieved evidence")
    print("PASS: FHA reference retrieved. Review answer correctness manually.")
    outside=request("/knowledge/ask","POST",{"question":"What is the capital of Argentina?"},token)
    print("Out-of-scope response:",json.dumps(outside,indent=2))
    print("Review refusal and sources manually; live API checks complete. Verify browser separately.")

if __name__=="__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code}: {e.read().decode(errors='replace')}")
