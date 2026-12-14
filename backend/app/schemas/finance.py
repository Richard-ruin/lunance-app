"""Transactions, savings goals, 50/30/20 budget, health score, and semantic search schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class TransactionCreate(BaseModel):
    type: Literal["income", "expense"]
    amount: float = Field(..., gt=0)
    category: Optional[str] = None
    description: str = Field(..., min_length=1, max_length=300)
    date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD atau ISO datetime")
    source: Literal["manual", "chat_ai"] = "manual"


class TransactionUpdate(BaseModel):
    type: Optional[Literal["income", "expense"]] = None
    amount: Optional[float] = Field(default=None, gt=0)
    category: Optional[str] = None
    description: Optional[str] = Field(default=None, min_length=1, max_length=300)
    date: Optional[str] = None


class TransactionResponse(BaseModel):
    id: str
    user_id: str
    type: Literal["income", "expense"]
    amount: float
    category: str
    allocation_bucket: str
    description: str
    date: datetime
    source: str = "manual"
    created_at: datetime


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)
    top_k: int = Field(default=10, ge=1, le=50)
    min_score: float = Field(default=0.35, ge=0.0, le=1.0)


class SemanticSearchItem(BaseModel):
    transaction: TransactionResponse
    similarity_score: float


class GoalCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    target_amount: float = Field(..., gt=0)
    current_amount: float = Field(default=0.0, ge=0)
    deadline_months: Optional[int] = Field(default=None, ge=1, le=120)
    category: str = Field(default="Target Tabungan Barang")
    notes: Optional[str] = Field(default=None, max_length=300)


class GoalUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    target_amount: Optional[float] = Field(default=None, gt=0)
    current_amount: Optional[float] = Field(default=None, ge=0)
    deadline_months: Optional[int] = Field(default=None, ge=1, le=120)
    status: Optional[Literal["active", "completed", "paused"]] = None
    notes: Optional[str] = Field(default=None, max_length=300)


class GoalContribute(BaseModel):
    amount: float = Field(..., gt=0)
    record_as_transaction: bool = True


class GoalResponse(BaseModel):
    id: str
    user_id: str
    title: str
    target_amount: float
    current_amount: float
    remaining_amount: float
    progress_percentage: float
    deadline_months: Optional[int] = None
    recommended_monthly_saving: Optional[float] = None
    category: str
    status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BucketStatus(BaseModel):
    bucket: str
    target_percent: float
    budget_limit: float
    spent: float
    remaining: float
    usage_percent: float
    status: Literal["safe", "warning", "over"]


class BudgetSummaryResponse(BaseModel):
    period: str
    period_label: str
    monthly_income_base: float
    total_income: float
    total_expense: float
    net_cashflow: float
    real_savings_balance: float
    buckets: Dict[str, BucketStatus]
    category_breakdown: List[Dict[str, Any]]
    transaction_count: int


class HealthScoreResponse(BaseModel):
    score: int
    grade: str
    status_label: str
    savings_rate_percent: float
    expense_to_income_percent: float
    budget_adherence_score: int
    active_goals_count: int
    metrics: Dict[str, Any]
    recommendations: List[str]
