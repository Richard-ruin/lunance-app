"""Chat session management, message persistence, and interactive pending-action confirmation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from bson import ObjectId
from fastapi import HTTPException, status

from ..core.database import get_db
from ..core.timezone import ensure_wib, format_rupiah, now_wib
from ..schemas.chat import (
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionResponse,
    ChatTurnResponse,
    NLUDebugInfo,
    PendingActionPayload,
)
from ..schemas.finance import GoalCreate, TransactionCreate
from .finance_service import finance_service
from .luna_assistant import luna_assistant


def _serialize_session(doc: Dict[str, Any], msg_count: int = 0, preview: Optional[str] = None) -> ChatSessionResponse:
    return ChatSessionResponse(
        id=str(doc["_id"]),
        user_id=str(doc["user_id"]),
        title=doc.get("title", "Obrolan Baru"),
        message_count=msg_count,
        last_message_preview=preview,
        created_at=ensure_wib(doc["created_at"]),
        updated_at=ensure_wib(doc.get("updated_at", doc["created_at"])),
    )


def _serialize_message(doc: Dict[str, Any]) -> ChatMessageResponse:
    nlu = NLUDebugInfo(**doc["nlu"]) if doc.get("nlu") else None
    pending = PendingActionPayload(**doc["pending_action"]) if doc.get("pending_action") else None
    return ChatMessageResponse(
        id=str(doc["_id"]),
        session_id=str(doc["session_id"]),
        role=doc["role"],
        content=doc["content"],
        timestamp=ensure_wib(doc["timestamp"]),
        nlu=nlu,
        pending_action=pending,
        rich_data=doc.get("rich_data"),
    )


class ChatService:
    def create_session(self, user_id: str, title: str = "Obrolan Baru") -> ChatSessionResponse:
        db = get_db()
        now = now_wib()
        doc = {
            "user_id": user_id,
            "title": title.strip() or "Obrolan Baru",
            "created_at": now,
            "updated_at": now,
        }
        res = db.chat_sessions.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _serialize_session(doc, msg_count=0, preview=None)

    def list_sessions(self, user_id: str) -> List[ChatSessionResponse]:
        db = get_db()
        sessions = list(db.chat_sessions.find({"user_id": user_id}).sort("updated_at", -1).limit(50))
        out: List[ChatSessionResponse] = []
        for s in sessions:
            sid = str(s["_id"])
            count = db.chat_messages.count_documents({"session_id": sid})
            last = db.chat_messages.find_one({"session_id": sid}, sort=[("timestamp", -1)])
            preview = (last["content"][:80] + "...") if last and len(last["content"]) > 80 else (last["content"] if last else None)
            out.append(_serialize_session(s, msg_count=count, preview=preview))
        return out

    def rename_session(self, user_id: str, session_id: str, title: str) -> ChatSessionResponse:
        if not ObjectId.is_valid(session_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID sesi tidak valid.")
        db = get_db()
        res = db.chat_sessions.update_one(
            {"_id": ObjectId(session_id), "user_id": user_id},
            {"$set": {"title": title.strip(), "updated_at": now_wib()}},
        )
        if res.matched_count == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesi chat tidak ditemukan.")
        s = db.chat_sessions.find_one({"_id": ObjectId(session_id)})
        count = db.chat_messages.count_documents({"session_id": session_id})
        return _serialize_session(s, msg_count=count)

    def delete_session(self, user_id: str, session_id: str) -> bool:
        if not ObjectId.is_valid(session_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID sesi tidak valid.")
        db = get_db()
        res = db.chat_sessions.delete_one({"_id": ObjectId(session_id), "user_id": user_id})
        if res.deleted_count == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesi chat tidak ditemukan.")
        db.chat_messages.delete_many({"session_id": session_id})
        db.pending_actions.delete_many({"session_id": session_id, "user_id": user_id})
        return True

    def get_messages(self, user_id: str, session_id: str, limit: int = 100) -> List[ChatMessageResponse]:
        if not ObjectId.is_valid(session_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID sesi tidak valid.")
        db = get_db()
        session = db.chat_sessions.find_one({"_id": ObjectId(session_id), "user_id": user_id})
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesi chat tidak ditemukan.")
        docs = db.chat_messages.find({"session_id": session_id}).sort("timestamp", 1).limit(limit)
        return [_serialize_message(d) for d in docs]

    def send_message(self, user_doc: Dict[str, Any], req: ChatMessageRequest) -> ChatTurnResponse:
        db = get_db()
        user_id = str(user_doc["_id"])

        session_id = req.session_id
        if not session_id:
            auto_title = req.message.strip()[:45]
            session = self.create_session(user_id, title=auto_title)
            session_id = session.id
        else:
            if not ObjectId.is_valid(session_id):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID sesi tidak valid.")
            existing = db.chat_sessions.find_one({"_id": ObjectId(session_id), "user_id": user_id})
            if not existing:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesi chat tidak ditemukan.")

        now = now_wib()
        user_msg_doc = {
            "session_id": session_id,
            "user_id": user_id,
            "role": "user",
            "content": req.message.strip(),
            "timestamp": now,
            "nlu": None,
            "pending_action": None,
            "rich_data": None,
        }
        u_res = db.chat_messages.insert_one(user_msg_doc)
        user_msg_doc["_id"] = u_res.inserted_id

        # Run local IndoBERT v2 + Dynamic Response Engine
        reply_text, nlu_info, pending_action, rich_data = luna_assistant.process(
            user_doc=user_doc,
            message=req.message.strip(),
            session_id=session_id,
            auto_confirm=req.auto_confirm,
        )

        bot_now = now_wib()
        bot_msg_doc = {
            "session_id": session_id,
            "user_id": user_id,
            "role": "assistant",
            "content": reply_text,
            "timestamp": bot_now,
            "nlu": nlu_info.model_dump(mode="json"),
            "pending_action": pending_action.model_dump(mode="json") if pending_action else None,
            "rich_data": rich_data,
        }
        b_res = db.chat_messages.insert_one(bot_msg_doc)
        bot_msg_doc["_id"] = b_res.inserted_id

        # Auto-title if session still has default title
        db.chat_sessions.update_one(
            {"_id": ObjectId(session_id)},
            {"$set": {"updated_at": bot_now}},
        )

        return ChatTurnResponse(
            session_id=session_id,
            user_message=_serialize_message(user_msg_doc),
            assistant_message=_serialize_message(bot_msg_doc),
        )

    def confirm_action(
        self,
        user_id: str,
        action_id: str,
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        db = get_db()
        action = db.pending_actions.find_one({"action_id": action_id, "user_id": user_id})
        if not action:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aksi konfirmasi tidak ditemukan.")
        if action.get("status") != "pending":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Aksi sudah berstatus {action.get('status')}.")

        payload = dict(action["payload"])
        if overrides:
            payload.update({k: v for k, v in overrides.items() if v is not None})

        action_type = action["action_type"]
        saved_item: Dict[str, Any]
        confirmation_text: str

        if action_type in ("record_income", "record_expense"):
            tx = finance_service.create_transaction(
                user_id,
                TransactionCreate(
                    type=payload.get("type", "income" if action_type == "record_income" else "expense"),
                    amount=float(payload["amount"]),
                    category=payload.get("category"),
                    description=payload.get("description", "Transaksi via Luna"),
                    date=payload.get("date"),
                    source="chat_ai",
                ),
            )
            saved_item = tx.model_dump(mode="json")
            jenis = "Pemasukan" if tx.type == "income" else "Pengeluaran"
            confirmation_text = f"{jenis} **{format_rupiah(tx.amount)}** ({tx.category}) berhasil disimpan!"
        elif action_type == "create_goal":
            goal = finance_service.create_goal(
                user_id,
                GoalCreate(
                    title=payload["title"],
                    target_amount=float(payload["target_amount"]),
                    current_amount=float(payload.get("current_amount", 0.0)),
                    deadline_months=payload.get("deadline_months"),
                    category=payload.get("category", "Target Tabungan Barang"),
                ),
            )
            saved_item = goal.model_dump(mode="json")
            confirmation_text = f"Target tabungan **{goal.title}** ({format_rupiah(goal.target_amount)}) berhasil disimpan!"
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tipe aksi tidak didukung.")

        now = now_wib()
        db.pending_actions.update_one(
            {"_id": action["_id"]},
            {"$set": {"status": "confirmed", "confirmed_at": now, "payload": payload}},
        )
        db.chat_messages.update_one(
            {"pending_action.action_id": action_id, "user_id": user_id},
            {"$set": {"pending_action.status": "confirmed", "pending_action.payload": payload}},
        )

        return {
            "status": "confirmed",
            "action_id": action_id,
            "action_type": action_type,
            "message": confirmation_text,
            "saved_item": saved_item,
        }

    def cancel_action(self, user_id: str, action_id: str) -> Dict[str, Any]:
        db = get_db()
        action = db.pending_actions.find_one({"action_id": action_id, "user_id": user_id})
        if not action:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aksi konfirmasi tidak ditemukan.")

        db.pending_actions.update_one(
            {"_id": action["_id"]},
            {"$set": {"status": "cancelled", "cancelled_at": now_wib()}},
        )
        db.chat_messages.update_one(
            {"pending_action.action_id": action_id, "user_id": user_id},
            {"$set": {"pending_action.status": "cancelled"}},
        )
        return {"status": "cancelled", "action_id": action_id, "message": "Pencatatan dibatalkan."}


chat_service = ChatService()
