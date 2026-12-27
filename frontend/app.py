"""MortgageIQ local demo: account-scoped pipeline and educational assistant."""
import os
from datetime import date
import streamlit as st
import plotly.express as px
from api_client import Client, APIError

st.set_page_config(page_title="MortgageIQ AI", page_icon="🏠", layout="wide")
URL = os.getenv("API_URL", "http://localhost:8000")
STAGES = ["new", "processing", "review", "closed", "withdrawn"]

def call(method, path, payload=None):
    """Call the backend using the signed-in account token."""
    return Client(URL, st.session_state.get("token")).request(method, path, payload)

def login_screen():
    """Render account registration and sign-in forms."""
    st.title("MortgageIQ AI")
    st.caption("Mortgage CRM • Pipeline management • AI knowledge assistant")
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
    """Render account-scoped pipeline and task metrics."""
    d = call("GET", "/dashboard")
    tasks = call("GET", "/follow-ups")
    cols = st.columns(4)
    cols[0].metric("Borrower aliases", d["borrower_count"])
    cols[1].metric("Loan records", d["loan_count"])
    cols[2].metric("Recorded principal", f'${d["total_amount_dollars"]:,}')
    cols[3].metric("Open follow-ups", sum(not t["completed"] for t in tasks))
    st.caption("Fictional records; recorded principal is not funded volume or revenue.")
    st.markdown("#### Pipeline at a glance")
    stage_cols = st.columns(len(STAGES))
    for col, stage in zip(stage_cols, STAGES):
        with col.container(border=True):
            st.caption(stage.title())
            st.markdown(f"### {d['stages'].get(stage, 0)}")
    st.markdown("#### Loan distribution")
    fig = px.bar(x=list(d["stages"]), y=list(d["stages"].values()), labels={"x":"Pipeline stage","y":"Loans"},
                 color_discrete_sequence=["#1b8277"])
    fig.update_layout(height=350, margin=dict(l=20,r=20,t=15,b=20), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.subheader("Upcoming follow-ups")
    pending = [t for t in tasks if not t["completed"]]
    if pending:
        aliases = {b["id"]: b["alias"] for b in call("GET", "/borrowers")}
        st.dataframe([{"Borrower": aliases.get(t["borrower_id"], "Unknown"),
                       "Task": t["title"], "Due": t["due_date"],
                       "Status": "Overdue" if t["due_date"] < date.today().isoformat() else "Open"}
                      for t in pending[:5]], hide_index=True, width="stretch")
    else:
        st.info("No open follow-ups. Schedule one in Follow-ups.")
    st.subheader("Loan records")
    records = call("GET", "/loans")
    if records:
        st.dataframe(records, width="stretch", hide_index=True)
    else:
        st.info("Create a borrower alias and add a fictional loan in Pipeline.")

def pipeline():
    """Create fictional borrower and loan records and manage loan stages."""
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

def contacts():
    """Search fictional borrower aliases and inspect the related records."""
    st.subheader("Contact directory")
    st.caption("Use synthetic aliases only. Add contacts in Pipeline.")
    borrowers = call("GET", "/borrowers")
    loans = call("GET", "/loans")
    tasks = call("GET", "/follow-ups")
    query = st.text_input("Search borrower aliases").strip().casefold()
    matches = [b for b in borrowers if query in b["alias"].casefold()]
    if not matches:
        st.info("No matching contacts.")
        return
    st.dataframe([{"ID": b["id"], "Contact": b["alias"],
                   "Loans": sum(l["borrower_id"] == b["id"] for l in loans),
                   "Open follow-ups": sum(t["borrower_id"] == b["id"] and not t["completed"] for t in tasks)}
                  for b in matches], hide_index=True, width="stretch")
    mapping = {b["id"]: b["alias"] for b in matches}
    bid = st.selectbox("View contact", list(mapping), format_func=lambda i: f"{mapping[i]} (#{i})")
    with st.container(border=True):
        st.subheader(mapping[bid])
        related = [l for l in loans if l["borrower_id"] == bid]
        st.metric("Recorded principal", f"${sum(l['amount_dollars'] for l in related):,}")
        st.write("Loan records")
        if related:
            st.dataframe(related, hide_index=True, width="stretch")
        else:
            st.caption("No loans yet.")
        st.write("Follow-up history")
        related_tasks = [t for t in tasks if t["borrower_id"] == bid]
        if related_tasks:
            st.dataframe(related_tasks, hide_index=True, width="stretch")
        else:
            st.caption("No follow-ups yet.")

def follow_ups():
    """Schedule, review and complete account-scoped follow-up tasks."""
    st.subheader("Follow-up planner")
    st.caption("Use fictional task descriptions; no real customer data.")
    borrowers = call("GET", "/borrowers")
    if not borrowers:
        st.info("Create a fictional borrower in Pipeline first.")
        return
    mapping = {b["id"]: b["alias"] for b in borrowers}
    with st.form("create_followup"):
        bid = st.selectbox("Contact", list(mapping), format_func=lambda i: f"{mapping[i]} (#{i})")
        title = st.text_input("Follow-up task", max_chars=160, placeholder="Schedule demo callback")
        due = st.date_input("Due date", value=date.today())
        if st.form_submit_button("Schedule follow-up", type="primary"):
            call("POST", "/follow-ups", {"borrower_id": bid, "title": title, "due_date": due.isoformat()})
            st.success("Follow-up scheduled.")
    tasks = call("GET", "/follow-ups")
    today = date.today().isoformat()
    cols = st.columns(3)
    cols[0].metric("Open", sum(not t["completed"] for t in tasks))
    cols[1].metric("Overdue", sum(not t["completed"] and t["due_date"] < today for t in tasks))
    cols[2].metric("Completed", sum(t["completed"] for t in tasks))
    status = st.radio("Show tasks", ["Open", "Completed", "All"], horizontal=True)
    for task in tasks:
        if status != "All" and task["completed"] != (status == "Completed"):
            continue
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.write(task["title"])
            left.caption(f"{mapping.get(task['borrower_id'], 'Unknown')} · Due {task['due_date']} · #{task['id']}")
            if not task["completed"] and task["due_date"] < today:
                left.warning("Overdue")
            label = "Reopen" if task["completed"] else "Mark complete"
            if right.button(label, key=f"task_toggle_{task['id']}"):
                call("PATCH", f"/follow-ups/{task['id']}", {"completed": not task["completed"]})
                st.rerun()
    if not tasks:
        st.info("No follow-ups scheduled.")

def calculator():
    """Display an illustrative payment calculation without mutating widget state."""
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
    """Display generated answer, retrieval caveats and source passages."""
    st.write(result["answer"])
    st.caption("Retrieval confidence: " + result["confidence"])
    for warning in result["warnings"]:
        st.caption(warning)
    for s in result["sources"]:
        with st.expander(f'{s["label"]} · {s["source_file"]} · distance {s["distance"]:.3f}'):
            st.write(s["text"])

def assistant():
    """Index reference notes and display scoped educational chat responses."""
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
        question = question.strip()
        if not question:
            st.warning("Enter a question before searching.")
            return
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
        st.caption("MORTGAGE CRM WORKSPACE")
        st.write(st.session_state.get("username"))
        page = st.radio("Workspace", ["Overview", "Contacts", "Pipeline", "Follow-ups", "Calculator", "Knowledge assistant"], key="workspace_nav")
        if st.button("Sign out"):
            st.session_state.clear()
            st.rerun()
        st.divider()
        st.caption("Synthetic data only · No lending decisions")
    st.title(page)
    st.caption("MortgageIQ AI  /  " + page)
    try:
        {"Overview":dashboard,"Contacts":contacts,"Pipeline":pipeline,"Follow-ups":follow_ups,"Calculator":calculator,"Knowledge assistant":assistant}[page]()
    except APIError as e:
        st.error(str(e))
        if str(e).startswith("401:"):
            st.info("Session expired. Sign out and sign in again.")
