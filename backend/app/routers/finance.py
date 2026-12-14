"""Finance endpoints: transactions, semantic search, savings goals, 50/30/20 budget, health score, and Excel export."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from ..core.security import get_current_user
from ..core.timezone import today_wib
from ..ml.taxonomy import CATEGORY_LABELS, CATEGORY_TO_BUCKET
from ..schemas.finance import (
    BudgetSummaryResponse,
    GoalContribute,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
    HealthScoreResponse,
    SemanticSearchItem,
    SemanticSearchRequest,
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)
from ..services.finance_service import finance_service

router = APIRouter(prefix="/api/finance", tags=["Finance"])


@router.get("/categories")
def get_categories() -> Dict[str, Any]:
    return {
        "categories": CATEGORY_LABELS,
        "buckets": CATEGORY_TO_BUCKET,
    }


@router.post("/transactions", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> TransactionResponse:
    return finance_service.create_transaction(current_user["id"], payload)


@router.get("/transactions", response_model=List[TransactionResponse])
def list_transactions(
    tx_type: Optional[str] = Query(default=None, alias="type"),
    category: Optional[str] = Query(default=None),
    period: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> List[TransactionResponse]:
    return finance_service.list_transactions(
        user_id=current_user["id"],
        tx_type=tx_type,
        category=category,
        period=period,
        search=search,
        limit=limit,
        skip=skip,
    )


@router.put("/transactions/{tx_id}", response_model=TransactionResponse)
def update_transaction(
    tx_id: str,
    payload: TransactionUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> TransactionResponse:
    return finance_service.update_transaction(current_user["id"], tx_id, payload)


@router.delete("/transactions/{tx_id}")
def delete_transaction(
    tx_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    finance_service.delete_transaction(current_user["id"], tx_id)
    return {"deleted": True, "id": tx_id}


@router.post("/transactions/semantic-search", response_model=List[SemanticSearchItem])
def semantic_search_transactions(
    payload: SemanticSearchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> List[SemanticSearchItem]:
    return finance_service.semantic_search_transactions(
        user_id=current_user["id"],
        query=payload.query,
        top_k=payload.top_k,
        min_score=payload.min_score,
    )


@router.post("/goals", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> GoalResponse:
    return finance_service.create_goal(current_user["id"], payload)


@router.get("/goals", response_model=List[GoalResponse])
def list_goals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> List[GoalResponse]:
    return finance_service.list_goals(current_user["id"], status_filter=status_filter)


@router.put("/goals/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: str,
    payload: GoalUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> GoalResponse:
    return finance_service.update_goal(current_user["id"], goal_id, payload)


@router.post("/goals/{goal_id}/contribute", response_model=GoalResponse)
def contribute_goal(
    goal_id: str,
    payload: GoalContribute,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> GoalResponse:
    return finance_service.contribute_goal(current_user["id"], goal_id, payload)


@router.delete("/goals/{goal_id}")
def delete_goal(
    goal_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    finance_service.delete_goal(current_user["id"], goal_id)
    return {"deleted": True, "id": goal_id}


@router.get("/summary", response_model=BudgetSummaryResponse)
def get_summary(
    period: str = Query(default="this_month"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> BudgetSummaryResponse:
    return finance_service.get_budget_summary(current_user, period=period)


@router.get("/health", response_model=HealthScoreResponse)
def get_health_score(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> HealthScoreResponse:
    return finance_service.get_health_score(current_user)


@router.get("/export/xlsx")
def export_excel(
    period: str = Query(default="this_month"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    xlsx_bytes = finance_service.export_excel_bytes(current_user, period=period)
    filename = f"lunance_report_{period}_{today_wib().isoformat()}.xlsx"
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
