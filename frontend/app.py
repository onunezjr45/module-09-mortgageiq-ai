"""MortgageIQ local demo: account-scoped pipeline and educational assistant."""
import os
import streamlit as st
import plotly.express as px
from api_client import Client, APIError

st.set_page_config(page_title="MortgageIQ AI", page_icon="🏠", layout="wide")
URL = os.getenv("API_URL", "http://localhost:8000")
STAGES = ["new", "processing", "review", "closed", "withdrawn"]

def call(method, path, payload=None):
    return Client(URL, st.session_state.get("token")).request(method, path, payload)

def login_screen():
    st.title("MortgageIQ AI")
    st.caption("Mortgage workflow and educational reference assistant")
    st.info("Portfolio demo • Use fictional aliases and hypothetical loan data only. Never enter real customer information.")
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Sign in")
        with st.form("login"):
            name = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button("Sign in", type="primary")
        if submit:
            try:
                token = call("POST", "/auth/login", {"username": name, "password": password})
                st.session_state.token = token["access_token"]
                st.session_state.username = name.lower()
                st.session_state.messages = []
                st.rerun()
            except APIError as e:
                st.error(str(e))
    with right:
        st.subheader("Create a demo account")
        with st.form("register"):
            name = st.text_input("Choose username", help="Letters, numbers and underscores")
            password = st.text_input("Choose password (at least 12 characters)", type="password")
            submit = st.form_submit_button("Create account")
        if submit:
            try:
                call("POST", "/auth/register", {"username": name, "password": password})
                st.success("Account created. Sign in to continue.")
            except APIError as e:
                st.error(str(e))

def dashboard():
    d = call("GET", "/dashboard")
    cols = st.columns(3)
    cols[0].metric("Borrower aliases", d["borrower_count"])
    cols[1].metric("Loan records", d["loan_count"])
    cols[2].metric("Recorded principal", f'${d["total_amount_dollars"]:,}')
    st.caption("Fictional records; recorded principal is not funded volume or revenue.")
    fig = px.bar(x=list(d["stages"]), y=list(d["stages"].values()), labels={"x":"Pipeline stage","y":"Loans"},
                 color_discrete_sequence=["#1b8277"])
    fig.update_layout(height=350, margin=dict(l=20,r=20,t=15,b=20), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.subheader("Loan records")
    records = call("GET", "/loans")
    if records:
        st.dataframe(records, width="stretch", hide_index=True)
    else:
        st.info("Create a borrower alias and add a fictional loan in Pipeline.")

def pipeline():
    st.subheader("Borrowers and loans")
    with st.form("borrower"):
        alias = st.text_input("Fictional borrower alias", placeholder="Sample Borrower A")
        if st.form_submit_button("Add borrower"):
            call("POST", "/borrowers", {"alias": alias})
            st.success("Borrower alias added.")
    borrowers = call("GET", "/borrowers")
    if not borrowers:
        st.info("Add an alias to create a loan.")
        return
    mapping = {b["id"]: b["alias"] for b in borrowers}
    with st.form("loan"):
        bid = st.selectbox("Borrower", list(mapping), format_func=lambda i: f"{mapping[i]} (#{i})")
        amount = st.number_input("Hypothetical principal ($)", min_value=1000, max_value=10000000, value=250000, step=1000)
        purpose = st.selectbox("Purpose", ["purchase","refinance"])
        stage = st.selectbox("Stage", STAGES)
        if st.form_submit_button("Add sample loan", type="primary"):
            call("POST", "/loans", {"borrower_id": bid, "amount_dollars": int(amount), "purpose": purpose, "stage": stage})
            st.success("Loan record added.")
    loans = call("GET", "/loans")
    if loans:
        st.dataframe([{**x, "borrower": mapping.get(x["borrower_id"])} for x in loans], hide_index=True)
        with st.form("change"):
            lid = st.selectbox("Loan ID", [x["id"] for x in loans])
            stage = st.selectbox("New stage", STAGES)
            if st.form_submit_button("Update stage"):
                call("PATCH", f"/loans/{lid}", {"stage": stage})
                st.rerun()
        with st.form("delete"):
            lid = st.selectbox("Remove loan ID", [x["id"] for x in loans])
            confirm = st.checkbox("Confirm deletion of selected fictional record")
            if st.form_submit_button("Delete record"):
                if confirm:
                    call("DELETE", f"/loans/{lid}")
                    st.rerun()
                else:
                    st.warning("Confirm deletion first.")

def calculator():
    st.subheader("Illustrative amortization calculator")
    st.caption("Educational calculations only. Not a loan quote, offer, or recommendation.")
    with st.form("payment_form"):
        principal = st.number_input("Principal ($)", 1000.0, 10000000.0, 250000.0, step=1000.0)
        rate = st.number_input("Hypothetical annual interest (%)", 0.0, 25.0, 6.0, step=0.25)
        years = st.slider("Term (years)", 1, 40, 30)
        if st.form_submit_button("Calculate", type="primary"):
            result = call("POST", "/calculator", {"principal": principal, "annual_rate_percent": rate, "years": years})
            st.session_state.payment_result = result
    if result := st.session_state.get("payment_result"):
        a,b = st.columns(2)
        a.metric("Monthly principal and interest", f'${result["monthly_principal_interest"]:,.2f}')
        b.metric("Illustrative total interest", f'${result["total_interest"]:,.2f}')
        st.caption(result["note"])

def show_answer(result):
    st.write(result["answer"])
    st.caption("Retrieval confidence: " + result["confidence"])
    for warning in result["warnings"]:
        st.caption(warning)
    for s in result["sources"]:
        with st.expander(f'{s["label"]} · {s["source_file"]} · distance {s["distance"]:.3f}'):
            st.write(s["text"])

def assistant():
    st.subheader("Knowledge assistant")
    st.caption("General educational references only. Do not enter client data; each question is independent.")
    stats = call("GET", "/knowledge/stats")
    st.caption(f'{stats["documents"]} indexed documents · {stats["chunks"]} chunks · {stats["model"]}')
    if st.button("Index educational references"):
        with st.spinner("Indexing references..."):
            result = call("POST", "/knowledge/index")
        st.success(f'Indexed {result["chunks"]} chunks.')
    for message in st.session_state.setdefault("messages", []):
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["text"])
            else:
                show_answer(message["result"])
    if question := st.chat_input("Ask about mortgage terminology or workflow", max_chars=800):
        st.session_state.messages.append({"role":"user", "text":question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("Retrieving educational evidence..."):
                result = call("POST", "/knowledge/ask", {"question":question})
            show_answer(result)
        st.session_state.messages.append({"role":"assistant","result":result})

if not st.session_state.get("token"):
    login_screen()
else:
    with st.sidebar:
        st.title("MortgageIQ")
        st.caption("LOCAL WORKSPACE")
        st.write(st.session_state.get("username"))
        page = st.radio("Workspace", ["Overview", "Pipeline", "Calculator", "Knowledge assistant"])
        if st.button("Sign out"):
            st.session_state.clear()
            st.rerun()
        st.divider()
        st.caption("Synthetic data only · No lending decisions")
    st.title(page)
    try:
        {"Overview":dashboard,"Pipeline":pipeline,"Calculator":calculator,"Knowledge assistant":assistant}[page]()
    except APIError as e:
        st.error(str(e))
        if str(e).startswith("401:"):
            st.info("Session expired. Sign out and sign in again.")
