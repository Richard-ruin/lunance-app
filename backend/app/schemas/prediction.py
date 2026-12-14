"""Forecasting, anomaly detection, and savings projection schemas."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ForecastPoint(BaseModel):
    date: str
    predicted_expense: float
    lower_bound: float
    upper_bound: float


class MonthlyProjection(BaseModel):
    month: str
    projected_expense: float
    projected_income: float
    projected_savings: float
    cumulative_savings: float


class ForecastResponse(BaseModel):
    method: str
    history_days: int
    avg_daily_expense: float
    projected_next_30d_expense: float
    trend_direction: Literal["naik", "turun", "stabil"]
    trend_change_percent: float
    daily_forecast: List[ForecastPoint]
    monthly_projections: List[MonthlyProjection]
    summary_text: str


class AnomalyItem(BaseModel):
    transaction_id: str
    date: str
    category: str
    description: str
    amount: float
    expected_upper: float
    deviation_percent: float
    severity: Literal["medium", "high"]
    reason: str


class AnomalyResponse(BaseModel):
    method: str
    analyzed_transactions: int
    anomaly_count: int
    anomalies: List[AnomalyItem]
    summary_text: str


class PredictionInsightsResponse(BaseModel):
    forecast: ForecastResponse
    anomalies: AnomalyResponse
    top_categories: List[Dict[str, Any]]
    actionable_tips: List[str]
