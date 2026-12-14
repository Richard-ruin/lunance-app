"""Chat session, message, IndoBERT NLU metadata, and interactive confirmation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    title: Optional[str] = Field(default="Obrolan Baru", max_length=120)


class ChatSessionRename(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class ChatMessageRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=1000)
    auto_confirm: bool = Field(
        default=False,
        description="Jika True, transaksi/goal langsung disimpan tanpa menunggu kartu konfirmasi.",
    )


class PendingActionConfirm(BaseModel):
    action_id: str
    overrides: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Opsional: perubahan nominal/kategori/deskripsi sebelum disimpan.",
    )


class PendingActionCancel(BaseModel):
    action_id: str


class NLUDebugInfo(BaseModel):
    intent: str
    intent_confidence: float
    category: Optional[str] = None
    category_confidence: Optional[float] = None
    allocation_bucket: Optional[str] = None
    entities: Dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0
    model: str = "indobenchmark/indobert-base-p1 (fine-tuned v2)"


class PendingActionPayload(BaseModel):
    action_id: str
    action_type: Literal["record_income", "record_expense", "create_goal"]
    status: Literal["pending", "confirmed", "cancelled"] = "pending"
    summary: str
    payload: Dict[str, Any]


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime
    nlu: Optional[NLUDebugInfo] = None
    pending_action: Optional[PendingActionPayload] = None
    rich_data: Optional[Dict[str, Any]] = None


class ChatTurnResponse(BaseModel):
    session_id: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class ChatSessionResponse(BaseModel):
    id: str
    user_id: str
    title: str
    message_count: int = 0
    last_message_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class NLUAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
