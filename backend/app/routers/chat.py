"""Chat REST + WebSocket endpoints powered by local IndoBERT v2."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status

from ..core.security import get_current_user, get_user_from_token
from ..ml.indobert_engine import get_indobert_engine
from ..schemas.chat import (
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionCreate,
    ChatSessionRename,
    ChatSessionResponse,
    ChatTurnResponse,
    NLUAnalyzeRequest,
    NLUDebugInfo,
    PendingActionCancel,
    PendingActionConfirm,
)
from ..services.chat_service import chat_service
from ..services.websocket_manager import ws_manager

router = APIRouter(tags=["Chat & IndoBERT NLU"])


@router.post("/api/chat/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: ChatSessionCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> ChatSessionResponse:
    return chat_service.create_session(current_user["id"], title=payload.title or "Obrolan Baru")


@router.get("/api/chat/sessions", response_model=List[ChatSessionResponse])
def list_sessions(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> List[ChatSessionResponse]:
    return chat_service.list_sessions(current_user["id"])


@router.put("/api/chat/sessions/{session_id}", response_model=ChatSessionResponse)
def rename_session(
    session_id: str,
    payload: ChatSessionRename,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> ChatSessionResponse:
    return chat_service.rename_session(current_user["id"], session_id, payload.title)


@router.delete("/api/chat/sessions/{session_id}")
def delete_session(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    chat_service.delete_session(current_user["id"], session_id)
    return {"deleted": True, "id": session_id}


@router.get("/api/chat/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
def get_messages(
    session_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> List[ChatMessageResponse]:
    return chat_service.get_messages(current_user["id"], session_id, limit=limit)


@router.post("/api/chat/send", response_model=ChatTurnResponse)
def send_message(
    payload: ChatMessageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> ChatTurnResponse:
    return chat_service.send_message(current_user, payload)


@router.post("/api/chat/confirm-action")
def confirm_action(
    payload: PendingActionConfirm,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    return chat_service.confirm_action(
        user_id=current_user["id"],
        action_id=payload.action_id,
        overrides=payload.overrides,
    )


@router.post("/api/chat/cancel-action")
def cancel_action(
    payload: PendingActionCancel,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    return chat_service.cancel_action(
        user_id=current_user["id"],
        action_id=payload.action_id,
    )


@router.post("/api/chat/nlu-analyze", response_model=NLUDebugInfo)
def nlu_analyze(
    payload: NLUAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> NLUDebugInfo:
    nlu = get_indobert_engine().analyze(payload.text)
    return NLUDebugInfo(
        intent=nlu.intent,
        intent_confidence=round(nlu.intent_confidence, 4),
        category=nlu.category,
        category_confidence=round(nlu.category_confidence, 4) if nlu.category_confidence is not None else None,
        allocation_bucket=nlu.allocation_bucket,
        entities=nlu.entities,
        latency_ms=round(nlu.latency_ms, 2),
    )


@router.websocket("/ws/chat/{session_id}")
async def chat_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
) -> None:
    try:
        user_doc = get_user_from_token(token)
    except Exception:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(session_id, websocket)
    try:
        await websocket.send_json({"event": "connected", "session_id": session_id})
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type", "message")

            if event_type == "ping":
                await websocket.send_json({"event": "pong"})
                continue

            if event_type == "confirm_action":
                res = chat_service.confirm_action(
                    user_id=user_doc["id"],
                    action_id=data["action_id"],
                    overrides=data.get("overrides"),
                )
                await ws_manager.send_json(session_id, {"event": "action_confirmed", "data": res})
                continue

            if event_type == "cancel_action":
                res = chat_service.cancel_action(
                    user_id=user_doc["id"],
                    action_id=data["action_id"],
                )
                await ws_manager.send_json(session_id, {"event": "action_cancelled", "data": res})
                continue

            text = (data.get("message") or "").strip()
            if not text:
                continue

            await ws_manager.send_json(session_id, {"event": "typing", "is_typing": True})
            turn = chat_service.send_message(
                user_doc,
                ChatMessageRequest(
                    session_id=session_id,
                    message=text,
                    auto_confirm=bool(data.get("auto_confirm", False)),
                ),
            )
            await ws_manager.send_json(session_id, {"event": "typing", "is_typing": False})
            await ws_manager.send_json(
                session_id,
                {"event": "chat_turn", "data": turn.model_dump(mode="json")},
            )
    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
    except Exception:
        ws_manager.disconnect(session_id, websocket)
