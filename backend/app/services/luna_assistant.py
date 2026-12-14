"""Dynamic Local Response Engine powered 100% by Fine-Tuned IndoBERT v2 + Real MongoDB Data (Zero External API)."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Tuple

from ..core.database import get_db
from ..core.timezone import format_rupiah, now_wib
from ..ml.indobert_engine import NLUResult, get_indobert_engine
from ..ml.taxonomy import INCOME_CATEGORIES, bucket_for_category
from ..schemas.chat import NLUDebugInfo, PendingActionPayload
from ..schemas.finance import GoalCreate, GoalUpdate, TransactionCreate
from .finance_service import finance_service
from .prediction_service import prediction_service


class LunaAssistantEngine:
    """
    Translates IndoBERT v2 NLU output + live MongoDB financial state into grounded,
    concise Indonesian responses and structured UI payloads (confirmation cards & rich data).
    """

    def process(
        self,
        user_doc: Dict[str, Any],
        message: str,
        session_id: str,
        auto_confirm: bool = False,
    ) -> Tuple[str, NLUDebugInfo, Optional[PendingActionPayload], Optional[Dict[str, Any]]]:
        engine = get_indobert_engine()
        nlu: NLUResult = engine.analyze(message)
        user_id = str(user_doc["_id"])

        nlu_info = NLUDebugInfo(
            intent=nlu.intent,
            intent_confidence=round(nlu.intent_confidence, 4),
            category=nlu.category,
            category_confidence=round(nlu.category_confidence, 4) if nlu.category_confidence is not None else None,
            allocation_bucket=nlu.allocation_bucket,
            entities=nlu.entities,
            latency_ms=round(nlu.latency_ms, 2),
        )

        intent = nlu.intent
        if intent in ("record_income", "record_expense"):
            return self._handle_record_transaction(user_id, message, nlu, nlu_info, session_id, auto_confirm)
        if intent == "create_goal":
            return self._handle_create_goal(user_id, message, nlu, nlu_info, session_id, auto_confirm)
        if intent == "query_balance":
            return self._handle_query_balance(user_doc, nlu_info)
        if intent == "query_spending":
            return self._handle_query_spending(user_doc, nlu, nlu_info)
        if intent == "query_budget":
            return self._handle_query_budget(user_doc, nlu_info)
        if intent == "query_health":
            return self._handle_query_health(user_doc, nlu_info)
        if intent == "manage_goal":
            return self._handle_manage_goal(user_id, message, nlu, nlu_info)
        if intent == "financial_advice":
            return self._handle_financial_advice(user_doc, message, nlu, nlu_info)
        return self._handle_chitchat(user_doc, message, nlu_info)

    # ------------------------------------------------------------------
    # Write Intents (Interactive Confirmation Card or Auto-Confirm)
    # ------------------------------------------------------------------
    def _handle_record_transaction(
        self,
        user_id: str,
        message: str,
        nlu: NLUResult,
        nlu_info: NLUDebugInfo,
        session_id: str,
        auto_confirm: bool,
    ) -> Tuple[str, NLUDebugInfo, Optional[PendingActionPayload], Optional[Dict[str, Any]]]:
        tx_type = "income" if nlu.intent == "record_income" else "expense"
        amount = nlu.entities.get("amount")

        if not amount or float(amount) <= 0:
            label = "pemasukan" if tx_type == "income" else "pengeluaran"
            reply = (
                f"Aku menangkap kamu ingin mencatat {label}, tapi nominalnya belum terbaca. "
                f"Berapa nominal {label} tersebut? (contoh: *\"makan siang 25rb\"* atau *\"gaji 2,5jt\"*)"
            )
            return reply, nlu_info, None, None

        category = nlu.category
        if tx_type == "income" and (not category or category not in INCOME_CATEGORIES):
            category = "Uang Saku/Kiriman Ortu"
        elif tx_type == "expense" and (not category or category in INCOME_CATEGORIES):
            category = "Jajan & Kopi"

        bucket = "income" if tx_type == "income" else bucket_for_category(category)
        tx_date = nlu.entities.get("date")
        desc = nlu.entities.get("item_name") or message.strip()
        if len(desc) < 3:
            desc = message.strip()

        payload = {
            "type": tx_type,
            "amount": float(amount),
            "category": category,
            "allocation_bucket": bucket,
            "description": desc,
            "date": tx_date,
        }

        if auto_confirm:
            tx = finance_service.create_transaction(
                user_id,
                TransactionCreate(
                    type=tx_type,
                    amount=float(amount),
                    category=category,
                    description=desc,
                    date=tx_date,
                    source="chat_ai",
                ),
            )
            jenis = "Pemasukan" if tx_type == "income" else "Pengeluaran"
            reply = (
                f"{jenis} sebesar **{format_rupiah(tx.amount)}** berhasil dicatat ke kategori "
                f"**{tx.category}** ({tx.allocation_bucket.upper()})."
            )
            return reply, nlu_info, None, {"type": "transaction_saved", "transaction": tx.model_dump(mode="json")}

        action_id = uuid.uuid4().hex[:12]
        jenis = "Pemasukan" if tx_type == "income" else "Pengeluaran"
        summary = f"{jenis} {format_rupiah(amount)} • {category}"

        db = get_db()
        db.pending_actions.insert_one({
            "action_id": action_id,
            "user_id": user_id,
            "session_id": session_id,
            "action_type": nlu.intent,
            "status": "pending",
            "summary": summary,
            "payload": payload,
            "created_at": now_wib(),
        })

        pending = PendingActionPayload(
            action_id=action_id,
            action_type=nlu.intent,
            status="pending",
            summary=summary,
            payload=payload,
        )
        reply = (
            f"Aku deteksi {jenis.lower()} sebesar **{format_rupiah(amount)}** "
            f"untuk kategori **{category}** (*{desc}*). "
            "Cek kartu konfirmasi di bawah ya — klik **Simpan** jika sudah sesuai, atau **Edit** jika ingin diubah."
        )
        return reply, nlu_info, pending, None

    def _handle_create_goal(
        self,
        user_id: str,
        message: str,
        nlu: NLUResult,
        nlu_info: NLUDebugInfo,
        session_id: str,
        auto_confirm: bool,
    ) -> Tuple[str, NLUDebugInfo, Optional[PendingActionPayload], Optional[Dict[str, Any]]]:
        amount = nlu.entities.get("amount")
        title = nlu.entities.get("item_name") or "Target Tabungan Baru"
        duration = nlu.entities.get("duration_months")

        if not amount or float(amount) <= 0:
            reply = (
                f"Keren! Kamu mau membuat target tabungan **{title}**. "
                "Berapa target nominal yang ingin dikumpulkan? (contoh: *\"target beli laptop 10 juta dalam 10 bulan\"*)"
            )
            return reply, nlu_info, None, None

        category = nlu.category or "Target Tabungan Barang"
        payload = {
            "title": title.title() if title.islower() else title,
            "target_amount": float(amount),
            "current_amount": 0.0,
            "deadline_months": duration,
            "category": category,
        }

        if auto_confirm:
            goal = finance_service.create_goal(user_id, GoalCreate(**payload))
            monthly_hint = (
                f" Rekomendasi nabung: **{format_rupiah(goal.recommended_monthly_saving)}/bulan**."
                if goal.recommended_monthly_saving
                else ""
            )
            reply = f"Target tabungan **{goal.title}** sebesar **{format_rupiah(goal.target_amount)}** berhasil dibuat!{monthly_hint}"
            return reply, nlu_info, None, {"type": "goal_saved", "goal": goal.model_dump(mode="json")}

        action_id = uuid.uuid4().hex[:12]
        dur_text = f" ({duration} bulan)" if duration else ""
        summary = f"Target: {payload['title']} • {format_rupiah(amount)}{dur_text}"

        db = get_db()
        db.pending_actions.insert_one({
            "action_id": action_id,
            "user_id": user_id,
            "session_id": session_id,
            "action_type": "create_goal",
            "status": "pending",
            "summary": summary,
            "payload": payload,
            "created_at": now_wib(),
        })

        pending = PendingActionPayload(
            action_id=action_id,
            action_type="create_goal",
            status="pending",
            summary=summary,
            payload=payload,
        )
        monthly_txt = (
            f" Dengan durasi {duration} bulan, kamu perlu menabung sekitar **{format_rupiah(float(amount) / duration)}/bulan**."
            if duration
            else ""
        )
        reply = (
            f"Siap! Aku buatkan draf target tabungan **{payload['title']}** sebesar **{format_rupiah(amount)}**.{monthly_txt} "
            "Konfirmasi di kartu bawah untuk menyimpannya."
        )
        return reply, nlu_info, pending, None

    # ------------------------------------------------------------------
    # Read / Analytics Intents (Grounded in Live MongoDB Data)
    # ------------------------------------------------------------------
    def _handle_query_balance(
        self, user_doc: Dict[str, Any], nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        summary = finance_service.get_budget_summary(user_doc, period="this_month")
        reply = (
            f"Saldo tabungan real kamu saat ini **{format_rupiah(summary.real_savings_balance)}**.\n\n"
            f"Ringkasan **bulan ini**:\n"
            f"- Pemasukan tercatat: **{format_rupiah(summary.total_income)}**\n"
            f"- Pengeluaran tercatat: **{format_rupiah(summary.total_expense)}**\n"
            f"- Arus kas bersih: **{format_rupiah(summary.net_cashflow)}**"
        )
        return reply, nlu_info, None, {"type": "balance_summary", "summary": summary.model_dump(mode="json")}

    def _handle_query_spending(
        self, user_doc: Dict[str, Any], nlu: NLUResult, nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        period = nlu.entities.get("period") or "this_month"
        summary = finance_service.get_budget_summary(user_doc, period=period)
        top_cats = summary.category_breakdown[:3]

        if summary.total_expense == 0:
            reply = f"Belum ada pengeluaran yang tercatat untuk periode **{summary.period_label}**."
        else:
            lines = [
                f"Total pengeluaranmu untuk **{summary.period_label}** adalah **{format_rupiah(summary.total_expense)}** "
                f"({summary.transaction_count} transaksi)."
            ]
            if top_cats:
                lines.append("\nKategori terbesar:")
                for c in top_cats:
                    lines.append(f"- **{c['category']}**: {format_rupiah(c['total'])} ({c['percentage']}%)")
            reply = "\n".join(lines)

        return reply, nlu_info, None, {"type": "spending_summary", "summary": summary.model_dump(mode="json")}

    def _handle_query_budget(
        self, user_doc: Dict[str, Any], nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        summary = finance_service.get_budget_summary(user_doc, period="this_month")
        needs = summary.buckets["needs"]
        wants = summary.buckets["wants"]
        savings = summary.buckets["savings"]

        reply = (
            f"Status budget **50/30/20 bulan ini** (basis pemasukan {format_rupiah(summary.monthly_income_base)}):\n"
            f"- **Kebutuhan (Needs {needs.target_percent:.0f}%)**: {format_rupiah(needs.spent)} / {format_rupiah(needs.budget_limit)} "
            f"({needs.usage_percent}% — *{needs.status}*)\n"
            f"- **Keinginan (Wants {wants.target_percent:.0f}%)**: {format_rupiah(wants.spent)} / {format_rupiah(wants.budget_limit)} "
            f"({wants.usage_percent}% — *{wants.status}*)\n"
            f"- **Tabungan (Savings {savings.target_percent:.0f}%)**: {format_rupiah(savings.spent)} / target {format_rupiah(savings.budget_limit)}"
        )
        return reply, nlu_info, None, {"type": "budget_summary", "summary": summary.model_dump(mode="json")}

    def _handle_query_health(
        self, user_doc: Dict[str, Any], nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        health = finance_service.get_health_score(user_doc)
        forecast = prediction_service.forecast_spending(user_doc, horizon_days=30)
        recs = "\n".join(f"- {r}" for r in health.recommendations[:3])

        reply = (
            f"Skor kesehatan keuanganmu saat ini **{health.score}/100 (Grade {health.grade} — {health.status_label})**.\n"
            f"- Rasio tabungan: **{health.savings_rate_percent}%**\n"
            f"- Rasio pengeluaran vs pemasukan: **{health.expense_to_income_percent}%**\n"
            f"- Proyeksi pengeluaran 30 hari ke depan: **{format_rupiah(forecast.projected_next_30d_expense)}** (tren *{forecast.trend_direction}*)\n\n"
            f"Saran utama:\n{recs}"
        )
        return reply, nlu_info, None, {
            "type": "health_report",
            "health": health.model_dump(mode="json"),
            "forecast_30d": forecast.projected_next_30d_expense,
        }

    def _handle_manage_goal(
        self, user_id: str, message: str, nlu: NLUResult, nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        goals = finance_service.list_goals(user_id)
        action = nlu.entities.get("goal_action") or "list"
        amount = nlu.entities.get("amount")
        lower_msg = message.lower()

        if not goals:
            reply = "Kamu belum memiliki target tabungan. Coba ketik misalnya: *\"mau nabung beli laptop 10 juta dalam 10 bulan\"*."
            return reply, nlu_info, None, {"type": "goals_list", "goals": []}

        # Try matching a specific goal mentioned in the message
        matched = None
        for g in goals:
            if g.title.lower() in lower_msg or any(w in lower_msg for w in g.title.lower().split() if len(w) >= 3):
                matched = g
                break

        if action == "delete" and matched:
            finance_service.delete_goal(user_id, matched.id)
            reply = f"Target tabungan **{matched.title}** ({format_rupiah(matched.target_amount)}) berhasil dihapus."
            return reply, nlu_info, None, {"type": "goal_deleted", "deleted_id": matched.id}

        if action == "update" and matched and amount and float(amount) > 0:
            updated = finance_service.update_goal(user_id, matched.id, GoalUpdate(target_amount=float(amount)))
            reply = (
                f"Target tabungan **{updated.title}** berhasil diperbarui menjadi **{format_rupiah(updated.target_amount)}** "
                f"(progress saat ini {updated.progress_percentage}%)."
            )
            return reply, nlu_info, None, {"type": "goal_updated", "goal": updated.model_dump(mode="json")}

        lines = [f"Kamu punya **{len(goals)}** target tabungan:"]
        for g in goals:
            lines.append(
                f"- **{g.title}**: {format_rupiah(g.current_amount)} / {format_rupiah(g.target_amount)} "
                f"({g.progress_percentage}% — *{g.status}*)"
            )
        return "\n".join(lines), nlu_info, None, {
            "type": "goals_list",
            "goals": [g.model_dump(mode="json") for g in goals],
        }

    def _handle_financial_advice(
        self, user_doc: Dict[str, Any], message: str, nlu: NLUResult, nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, Dict[str, Any]]:
        summary = finance_service.get_budget_summary(user_doc, period="this_month")
        health = finance_service.get_health_score(user_doc)
        amount = nlu.entities.get("amount")

        # Affordability calculation when user mentions a price ("apakah saya mampu beli HP 6 juta?")
        if amount and float(amount) > 0:
            price = float(amount)
            balance = summary.real_savings_balance
            wants_rem = summary.buckets["wants"].remaining
            monthly_capacity = max(summary.monthly_income_base * 0.2, summary.net_cashflow, 0.0)

            if balance >= price * 1.5 and wants_rem >= price:
                verdict = "Bisa dibeli sekarang tanpa mengganggu dana daruratmu"
            elif balance >= price:
                verdict = "Saldo kamu cukup, tapi pembelian ini akan menguras sebagian besar tabungan"
            else:
                shortfall = price - max(balance, 0.0)
                if monthly_capacity > 0:
                    months_needed = max(1, int(round(shortfall / monthly_capacity)))
                    verdict = (
                        f"Belum disarankan dibeli sekarang (kurang {format_rupiah(shortfall)}). "
                        f"Dengan kemampuan nabung ~{format_rupiah(monthly_capacity)}/bulan, kamu bisa mencapainya dalam ~**{months_needed} bulan**"
                    )
                else:
                    verdict = f"Belum disarankan saat ini karena saldo real ({format_rupiah(balance)}) masih di bawah harga barang"

            reply = (
                f"Analisis kemampuan beli untuk **{format_rupiah(price)}**:\n"
                f"- Saldo tabungan real: **{format_rupiah(balance)}**\n"
                f"- Sisa budget Wants bulan ini: **{format_rupiah(wants_rem)}**\n"
                f"- Kesimpulan: {verdict}."
            )
            return reply, nlu_info, None, {
                "type": "affordability_check",
                "target_price": price,
                "real_balance": balance,
                "wants_remaining": wants_rem,
            }

        # General personalized advice backed by real data
        recs = "\n".join(f"- {r}" for r in health.recommendations)
        top_hint = ""
        if summary.category_breakdown:
            top_c = summary.category_breakdown[0]
            top_hint = (
                f"\nPos terbesar bulan ini ada di **{top_c['category']}** "
                f"({format_rupiah(top_c['total'])}, {top_c['percentage']}%)."
            )
        reply = (
            f"Berdasarkan data keuanganmu bulan ini (skor **{health.score}/100**, rasio tabungan **{health.savings_rate_percent}%**):{top_hint}\n\n"
            f"Rekomendasi praktis:\n{recs}"
        )
        return reply, nlu_info, None, {"type": "financial_advice", "health": health.model_dump(mode="json")}

    def _handle_chitchat(
        self, user_doc: Dict[str, Any], message: str, nlu_info: NLUDebugInfo
    ) -> Tuple[str, NLUDebugInfo, None, None]:
        name = user_doc.get("full_name") or user_doc.get("username") or "kamu"
        lower = message.lower()
        if any(w in lower for w in ("makasih", "terima kasih", "thanks", "thx")):
            return f"Sama-sama, {name}! Kapan pun mau catat transaksi atau cek keuangan, langsung chat Luna ya.", nlu_info, None, None

        reply = (
            f"Halo {name}! Aku **Luna**, asisten keuangan lokal berbasis **IndoBERT v2**.\n\n"
            "Kamu bisa langsung ngobrol santai untuk:\n"
            "- Catat transaksi: *\"abis beli kopi kenangan 28k\"* atau *\"dapet transferan ortu 1,5jt\"*\n"
            "- Cek saldo & budget 50/30/20: *\"saldo saya berapa?\"* atau *\"status budget bulan ini\"*\n"
            "- Buat & kelola target tabungan: *\"mau nabung beli laptop 10 juta dalam 10 bulan\"*\n"
            "- Cek kesehatan finansial & kemampuan beli: *\"apakah saya mampu beli HP 5 juta?\"*"
        )
        return reply, nlu_info, None, None


luna_assistant = LunaAssistantEngine()
