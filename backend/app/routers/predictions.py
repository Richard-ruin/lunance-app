"""Forecasting, anomaly detection, and predictive insights endpoints."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Query

from ..core.security import get_current_user
from ..schemas.prediction import (
    AnomalyResponse,
    ForecastResponse,
    PredictionInsightsResponse,
)
from ..services.prediction_service import prediction_service

router = APIRouter(prefix="/api/predictions", tags=["Predictions & Analytics"])


@router.get("/forecast", response_model=ForecastResponse)
def get_forecast(
    horizon_days: int = Query(default=30, ge=7, le=90),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> ForecastResponse:
    return prediction_service.forecast_spending(current_user, horizon_days=horizon_days)


@router.get("/anomalies", response_model=AnomalyResponse)
def get_anomalies(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> AnomalyResponse:
    return prediction_service.detect_anomalies(current_user)


@router.get("/insights", response_model=PredictionInsightsResponse)
def get_insights(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> PredictionInsightsResponse:
    return prediction_service.get_full_insights(current_user)
