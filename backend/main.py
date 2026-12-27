"""MortgageIQ FastAPI: authentication, scoped data, educational calculator, RAG."""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Depends, HTTPException, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from config import Settings
from db import database, User, Borrower, Loan, FollowUp
from security import signing_key, hash_password, verify_password, create_token, token_user
from schemas import (Credentials, Token, UserView, BorrowerCreate, BorrowerView, LoanCreate,
                     LoanView, LoanUpdate, Dashboard, PaymentRequest, PaymentResponse, Ask, Answer, KnowledgeStats,
                     FollowUpCreate, FollowUpView, FollowUpUpdate)
from calculator import payment
from rag import Knowledge

log = logging.getLogger(__name__)

def create_app(settings=None, knowledge=None):
    """Dependency-inject settings and RAG service for isolated tests."""
    settings = settings or Settings.from_env()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    key = signing_key(settings.data_dir)
    engine, sessions = database(settings.data_dir / "mortgageiq.sqlite")
    kb = knowledge if knowledge is not None else Knowledge(settings)
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_app):
        yield
        engine.dispose()

    app = FastAPI(title="MortgageIQ AI", version="1.0.0", lifespan=lifespan)

    def session():
        with sessions() as db:
            yield db

    def current_user(auth: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(session)):
        try:
            if auth is None:
                raise ValueError()
            user = db.get(User, token_user(auth.credentials, key))
            if user is None:
                raise ValueError()
            return user
        except ValueError:
            raise HTTPException(401, "Invalid or expired credentials", headers={"WWW-Authenticate": "Bearer"})

    def owned_borrower(db, uid, bid):
        result = db.scalar(select(Borrower).where(Borrower.id == bid, Borrower.user_id == uid))
        if result is None:
            raise HTTPException(404, "Borrower not found")
        return result

    def loan_query(uid):
        return select(Loan).join(Borrower, Loan.borrower_id == Borrower.id).where(Borrower.user_id == uid)

    def owned_loan(db, uid, lid):
        result = db.scalar(loan_query(uid).where(Loan.id == lid))
        if result is None:
            raise HTTPException(404, "Loan not found")
        return result

    def kb_call(method, *args):
        try:
            return method(*args)
        except Exception as exc:
            log.warning("Knowledge service failure: %s", type(exc).__name__)
            raise HTTPException(503, "Knowledge service unavailable. Check Ollama and model/index readiness.") from exc

    @app.get("/")
    def root():
        return {"application": "MortgageIQ AI", "status": "running", "docs": "/docs"}

    @app.get("/health")
    def health(response: Response, db=Depends(session)):
        try:
            db.execute(text("SELECT 1"))
            sql = "up"
        except Exception:
            sql = "down"
        info = kb.health()
        ok = sql == "up" and info["chromadb"] == "up" and info["ollama"] == "connected"
        response.status_code = 200 if ok else 503
        return {"status": "ok" if ok else "degraded", "database": sql, **info}

    @app.post("/auth/register", response_model=UserView, status_code=201)
    def register(body: Credentials, db=Depends(session)):
        user = User(username=body.username, password_hash=hash_password(body.password))
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Username unavailable")
        return user

    @app.post("/auth/login", response_model=Token)
    def login(body: Credentials, db=Depends(session)):
        user = db.scalar(select(User).where(User.username == body.username))
        if not user or not verify_password(body.password, user.password_hash):
            raise HTTPException(401, "Invalid credentials")
        return {"access_token": create_token(user.id, key)}

    @app.get("/me", response_model=UserView)
    def me(user=Depends(current_user)):
        return user

    @app.get("/borrowers", response_model=list[BorrowerView])
    def borrowers(user=Depends(current_user), db=Depends(session)):
        return list(db.scalars(select(Borrower).where(Borrower.user_id == user.id).order_by(Borrower.id)))

    @app.post("/borrowers", response_model=BorrowerView, status_code=201)
    def add_borrower(body: BorrowerCreate, user=Depends(current_user), db=Depends(session)):
        b = Borrower(user_id=user.id, alias=body.alias)
        db.add(b)
        db.commit()
        return b

    @app.get("/loans", response_model=list[LoanView])
    def loans(user=Depends(current_user), db=Depends(session)):
        return list(db.scalars(loan_query(user.id).order_by(Loan.id)))

    @app.post("/loans", response_model=LoanView, status_code=201)
    def add_loan(body: LoanCreate, user=Depends(current_user), db=Depends(session)):
        owned_borrower(db, user.id, body.borrower_id)
        loan = Loan(**body.model_dump())
        db.add(loan)
        db.commit()
        return loan

    @app.patch("/loans/{loan_id}", response_model=LoanView)
    def update(loan_id: int, body: LoanUpdate, user=Depends(current_user), db=Depends(session)):
        loan = owned_loan(db, user.id, loan_id)
        loan.stage = body.stage
        db.commit()
        return loan

    @app.delete("/loans/{loan_id}", status_code=204)
    def delete(loan_id: int, user=Depends(current_user), db=Depends(session)):
        db.delete(owned_loan(db, user.id, loan_id))
        db.commit()
        return Response(status_code=204)

    def follow_up_query(uid):
        return (select(FollowUp).join(Borrower, FollowUp.borrower_id == Borrower.id)
                .where(Borrower.user_id == uid))

    def owned_follow_up(db, uid, task_id):
        task = db.scalar(follow_up_query(uid).where(FollowUp.id == task_id))
        if task is None:
            raise HTTPException(404, "Follow-up not found")
        return task

    @app.get("/follow-ups", response_model=list[FollowUpView])
    def follow_ups(user=Depends(current_user), db=Depends(session)):
        return list(db.scalars(follow_up_query(user.id).order_by(
            FollowUp.completed, FollowUp.due_date, FollowUp.id)))

    @app.post("/follow-ups", response_model=FollowUpView, status_code=201)
    def create_follow_up(body: FollowUpCreate, user=Depends(current_user), db=Depends(session)):
        owned_borrower(db, user.id, body.borrower_id)
        task = FollowUp(**body.model_dump())
        db.add(task)
        db.commit()
        return task

    @app.patch("/follow-ups/{task_id}", response_model=FollowUpView)
    def update_follow_up(task_id: int, body: FollowUpUpdate, user=Depends(current_user), db=Depends(session)):
        task = owned_follow_up(db, user.id, task_id)
        task.completed = body.completed
        db.commit()
        return task

    @app.delete("/follow-ups/{task_id}", status_code=204)
    def delete_follow_up(task_id: int, user=Depends(current_user), db=Depends(session)):
        db.delete(owned_follow_up(db, user.id, task_id))
        db.commit()
        return Response(status_code=204)

    @app.get("/dashboard", response_model=Dashboard)
    def dashboard(user=Depends(current_user), db=Depends(session)):
        records = list(db.scalars(loan_query(user.id)))
        stages = {s: sum(x.stage == s for x in records) for s in ("new","processing","review","closed","withdrawn")}
        return {"borrower_count": len(list(db.scalars(select(Borrower.id).where(Borrower.user_id == user.id)))),
                "loan_count": len(records), "total_amount_dollars": sum(x.amount_dollars for x in records), "stages": stages}

    @app.post("/calculator", response_model=PaymentResponse)
    def calculate(body: PaymentRequest, _user=Depends(current_user)):
        return payment(body)

    @app.post("/knowledge/index", response_model=KnowledgeStats)
    def index(_user=Depends(current_user)):
        return kb_call(kb.index)

    @app.get("/knowledge/stats", response_model=KnowledgeStats)
    def stats(_user=Depends(current_user)):
        return kb_call(kb.stats)

    @app.post("/knowledge/ask", response_model=Answer)
    def ask(body: Ask, _user=Depends(current_user)):
        return kb_call(kb.ask, body.question)

    return app

app = create_app()
