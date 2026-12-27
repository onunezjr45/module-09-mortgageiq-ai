"""Pydantic contracts for all user-provided inputs and API outputs."""
from typing import Literal
from datetime import date
from pydantic import BaseModel, ConfigDict, Field, field_validator

Stage = Literal["new", "processing", "review", "closed", "withdrawn"]
Purpose = Literal["purchase", "refinance"]

class RootView(BaseModel):
    application: str
    status: Literal["running"]
    docs: str

class HealthView(BaseModel):
    status: Literal["ok", "degraded"]
    database: str
    chromadb: str
    ollama: str
    model: str

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=12, max_length=128)
    @field_validator("username")
    @classmethod
    def lowercase(cls, value):
        return value.lower()

class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"

class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str

class BorrowerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    alias: str = Field(min_length=1, max_length=80)

class BorrowerView(BorrowerCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

class LoanCreate(BaseModel):
    borrower_id: int = Field(gt=0)
    amount_dollars: int = Field(ge=1000, le=10_000_000, strict=True)
    purpose: Purpose
    stage: Stage = "new"

class LoanView(LoanCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

class LoanUpdate(BaseModel):
    stage: Stage

class Dashboard(BaseModel):
    borrower_count: int
    loan_count: int
    total_amount_dollars: int
    stages: dict[str, int]

class FollowUpCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    borrower_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=160)
    due_date: date

class FollowUpView(FollowUpCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    completed: bool

class FollowUpUpdate(BaseModel):
    completed: bool = Field(strict=True)

class PaymentRequest(BaseModel):
    principal: float = Field(gt=0, le=10_000_000, allow_inf_nan=False)
    annual_rate_percent: float = Field(ge=0, le=25, allow_inf_nan=False)
    years: int = Field(ge=1, le=40, strict=True)

class PaymentResponse(BaseModel):
    monthly_principal_interest: float
    total_interest: float
    note: str

class Ask(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=800)

class Source(BaseModel):
    label: str
    source_file: str
    chunk_index: int
    text: str
    distance: float

class Answer(BaseModel):
    answer: str
    sources: list[Source]
    confidence: Literal["high", "medium", "low"]
    warnings: list[str] = Field(default_factory=list)

class KnowledgeStats(BaseModel):
    documents: int
    chunks: int
    model: str
