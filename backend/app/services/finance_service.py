"""Core financial service: transactions, goals, 50/30/20 budget, health score, semantic search, and Excel export."""

from __future__ import annotations

import io
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId
from fastapi import HTTPException, status
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from ..core.database import get_db
from ..core.timezone import ensure_wib, format_rupiah, get_period_range, now_wib, parse_date_or_now
from ..ml.indobert_engine import get_indobert_engine
from ..ml.taxonomy import (
    CATEGORY_LABELS,
    CATEGORY_TO_BUCKET,
    INCOME_CATEGORIES,
    bucket_for_category,
)
from ..schemas.finance import (
    BucketStatus,
    BudgetSummaryResponse,
    GoalContribute,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
    HealthScoreResponse,
    SemanticSearchItem,
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)


def _serialize_tx(doc: Dict[str, Any]) -> TransactionResponse:
    return TransactionResponse(
        id=str(doc["_id"]),
        user_id=str(doc["user_id"]),
        type=doc["type"],
        amount=float(doc["amount"]),
        category=doc["category"],
        allocation_bucket=doc.get("allocation_bucket", bucket_for_category(doc["category"])),
        description=doc["description"],
        date=ensure_wib(doc["date"]),
        source=doc.get("source", "manual"),
        created_at=ensure_wib(doc.get("created_at", doc["date"])),
    )


def _serialize_goal(doc: Dict[str, Any]) -> GoalResponse:
    target = float(doc["target_amount"])
    current = float(doc.get("current_amount", 0.0))
    remaining = max(0.0, target - current)
    pct = round(min(100.0, (current / target * 100.0) if target > 0 else 0.0), 1)
    deadline_months = doc.get("deadline_months")
    monthly_saving = None
    if deadline_months and deadline_months > 0 and remaining > 0:
        monthly_saving = round(remaining / deadline_months, 0)

    return GoalResponse(
        id=str(doc["_id"]),
        user_id=str(doc["user_id"]),
        title=doc["title"],
        target_amount=target,
        current_amount=current,
        remaining_amount=remaining,
        progress_percentage=pct,
        deadline_months=deadline_months,
        recommended_monthly_saving=monthly_saving,
        category=doc.get("category", "Target Tabungan Barang"),
        status=doc.get("status", "active"),
        notes=doc.get("notes"),
        created_at=ensure_wib(doc["created_at"]),
        updated_at=ensure_wib(doc.get("updated_at", doc["created_at"])),
    )


class FinanceService:
    # ------------------------------------------------------------------
    # Transactions CRUD + IndoBERT Auto-Categorization & Semantic Search
    # ------------------------------------------------------------------
    def _resolve_category(self, tx_type: str, description: str, provided_category: Optional[str]) -> str:
        if provided_category and provided_category in CATEGORY_TO_BUCKET:
            return provided_category
        engine = get_indobert_engine()
        cat, _ = engine.predict_category(description)
        if tx_type == "income" and cat not in INCOME_CATEGORIES:
            return "Uang Saku/Kiriman Ortu"
        if tx_type == "expense" and cat in INCOME_CATEGORIES:
            return "Jajan & Kopi"
        return cat

    def create_transaction(self, user_id: str, data: TransactionCreate) -> TransactionResponse:
        db = get_db()
        category = self._resolve_category(data.type, data.description, data.category)
        bucket = "income" if data.type == "income" else bucket_for_category(category)
        tx_date = parse_date_or_now(data.date)
        now = now_wib()

        doc = {
            "user_id": user_id,
            "type": data.type,
            "amount": float(data.amount),
            "category": category,
            "allocation_bucket": bucket,
            "description": data.description.strip(),
            "date": tx_date,
            "source": data.source,
            "created_at": now,
            "updated_at": now,
        }
        res = db.transactions.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _serialize_tx(doc)

    def list_transactions(
        self,
        user_id: str,
        tx_type: Optional[str] = None,
        category: Optional[str] = None,
        period: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        skip: int = 0,
    ) -> List[TransactionResponse]:
        db = get_db()
        query: Dict[str, Any] = {"user_id": user_id}
        if tx_type in ("income", "expense"):
            query["type"] = tx_type
        if category:
            query["category"] = category
        if period:
            start, end, _ = get_period_range(period)
            query["date"] = {"$gte": start, "$lte": end}
        if search:
            query["$or"] = [
                {"description": {"$regex": search, "$options": "i"}},
                {"category": {"$regex": search, "$options": "i"}},
            ]

        cursor = db.transactions.find(query).sort("date", -1).skip(skip).limit(limit)
        return [_serialize_tx(doc) for doc in cursor]

    def update_transaction(self, user_id: str, tx_id: str, data: TransactionUpdate) -> TransactionResponse:
        if not ObjectId.is_valid(tx_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID transaksi tidak valid.")
        db = get_db()
        existing = db.transactions.find_one({"_id": ObjectId(tx_id), "user_id": user_id})
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan.")

        updates: Dict[str, Any] = {"updated_at": now_wib()}
        new_type = data.type or existing["type"]
        if data.type is not None:
            updates["type"] = data.type
        if data.amount is not None:
            updates["amount"] = float(data.amount)
        if data.description is not None:
            updates["description"] = data.description.strip()
        if data.category is not None:
            updates["category"] = data.category
            updates["allocation_bucket"] = "income" if new_type == "income" else bucket_for_category(data.category)
        if data.date is not None:
            updates["date"] = parse_date_or_now(data.date)

        db.transactions.update_one({"_id": ObjectId(tx_id)}, {"$set": updates})
        updated = db.transactions.find_one({"_id": ObjectId(tx_id)})
        return _serialize_tx(updated)

    def delete_transaction(self, user_id: str, tx_id: str) -> bool:
        if not ObjectId.is_valid(tx_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID transaksi tidak valid.")
        db = get_db()
        res = db.transactions.delete_one({"_id": ObjectId(tx_id), "user_id": user_id})
        if res.deleted_count == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaksi tidak ditemukan.")
        return True

    def semantic_search_transactions(
        self,
        user_id: str,
        query: str,
        top_k: int = 10,
        min_score: float = 0.35,
    ) -> List[SemanticSearchItem]:
        db = get_db()
        docs = list(db.transactions.find({"user_id": user_id}).sort("date", -1).limit(300))
        if not docs:
            return []

        candidates = [f"{d['description']} ({d['category']})" for d in docs]
        engine = get_indobert_engine()
        ranked = engine.semantic_search(query, candidates, top_k=top_k)

        results: List[SemanticSearchItem] = []
        for idx, score in ranked:
            if score >= min_score:
                results.append(
                    SemanticSearchItem(
                        transaction=_serialize_tx(docs[idx]),
                        similarity_score=round(float(score), 4),
                    )
                )
        return results

    # ------------------------------------------------------------------
    # Savings Goals CRUD + Contribute
    # ------------------------------------------------------------------
    def create_goal(self, user_id: str, data: GoalCreate) -> GoalResponse:
        db = get_db()
        now = now_wib()
        goal_status = "completed" if data.current_amount >= data.target_amount else "active"
        doc = {
            "user_id": user_id,
            "title": data.title.strip(),
            "target_amount": float(data.target_amount),
            "current_amount": float(data.current_amount),
            "deadline_months": data.deadline_months,
            "category": data.category,
            "status": goal_status,
            "notes": data.notes,
            "created_at": now,
            "updated_at": now,
        }
        res = db.goals.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _serialize_goal(doc)

    def list_goals(self, user_id: str, status_filter: Optional[str] = None) -> List[GoalResponse]:
        db = get_db()
        query: Dict[str, Any] = {"user_id": user_id}
        if status_filter:
            query["status"] = status_filter
        docs = db.goals.find(query).sort("created_at", -1)
        return [_serialize_goal(d) for d in docs]

    def update_goal(self, user_id: str, goal_id: str, data: GoalUpdate) -> GoalResponse:
        if not ObjectId.is_valid(goal_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID goal tidak valid.")
        db = get_db()
        existing = db.goals.find_one({"_id": ObjectId(goal_id), "user_id": user_id})
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target tabungan tidak ditemukan.")

        updates: Dict[str, Any] = {"updated_at": now_wib()}
        if data.title is not None:
            updates["title"] = data.title.strip()
        if data.target_amount is not None:
            updates["target_amount"] = float(data.target_amount)
        if data.current_amount is not None:
            updates["current_amount"] = float(data.current_amount)
        if data.deadline_months is not None:
            updates["deadline_months"] = data.deadline_months
        if data.notes is not None:
            updates["notes"] = data.notes
        if data.status is not None:
            updates["status"] = data.status
        else:
            t_amt = updates.get("target_amount", existing["target_amount"])
            c_amt = updates.get("current_amount", existing.get("current_amount", 0.0))
            if c_amt >= t_amt:
                updates["status"] = "completed"

        db.goals.update_one({"_id": ObjectId(goal_id)}, {"$set": updates})
        updated = db.goals.find_one({"_id": ObjectId(goal_id)})
        return _serialize_goal(updated)

    def contribute_goal(self, user_id: str, goal_id: str, data: GoalContribute) -> GoalResponse:
        if not ObjectId.is_valid(goal_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID goal tidak valid.")
        db = get_db()
        existing = db.goals.find_one({"_id": ObjectId(goal_id), "user_id": user_id})
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target tabungan tidak ditemukan.")

        new_amount = float(existing.get("current_amount", 0.0)) + float(data.amount)
        new_status = "completed" if new_amount >= float(existing["target_amount"]) else existing.get("status", "active")
        db.goals.update_one(
            {"_id": ObjectId(goal_id)},
            {"$set": {"current_amount": new_amount, "status": new_status, "updated_at": now_wib()}},
        )

        if data.record_as_transaction:
            self.create_transaction(
                user_id,
                TransactionCreate(
                    type="expense",
                    amount=data.amount,
                    category="Tabungan & Dana Darurat",
                    description=f"Setor tabungan target: {existing['title']}",
                    source="manual",
                ),
            )

        updated = db.goals.find_one({"_id": ObjectId(goal_id)})
        return _serialize_goal(updated)

    def delete_goal(self, user_id: str, goal_id: str) -> bool:
        if not ObjectId.is_valid(goal_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID goal tidak valid.")
        db = get_db()
        res = db.goals.delete_one({"_id": ObjectId(goal_id), "user_id": user_id})
        if res.deleted_count == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target tabungan tidak ditemukan.")
        return True

    # ------------------------------------------------------------------
    # 50/30/20 Budget Summary & Financial Health Score
    # ------------------------------------------------------------------
    def _compute_real_balance(self, user_doc: Dict[str, Any]) -> float:
        db = get_db()
        user_id = str(user_doc["_id"])
        initial_savings = float(user_doc.get("current_savings", 0.0))
        pipeline = [
            {"$match": {"user_id": user_id}},
            {"$group": {"_id": "$type", "total": {"$sum": "$amount"}}},
        ]
        totals = {row["_id"]: float(row["total"]) for row in db.transactions.aggregate(pipeline)}
        return initial_savings + totals.get("income", 0.0) - totals.get("expense", 0.0)

    def get_budget_summary(self, user_doc: Dict[str, Any], period: str = "this_month") -> BudgetSummaryResponse:
        db = get_db()
        user_id = str(user_doc["_id"])
        start, end, period_label = get_period_range(period)

        txs = list(db.transactions.find({"user_id": user_id, "date": {"$gte": start, "$lte": end}}))
        total_income = sum(float(t["amount"]) for t in txs if t["type"] == "income")
        total_expense = sum(float(t["amount"]) for t in txs if t["type"] == "expense")

        profile_income = float(user_doc.get("monthly_income", 0.0))
        income_base = max(total_income, profile_income)

        alloc = user_doc.get("budget_allocation") or {"needs": 50.0, "wants": 30.0, "savings": 20.0}
        bucket_spent: Dict[str, float] = {"needs": 0.0, "wants": 0.0, "savings": 0.0}
        cat_totals: Dict[str, Dict[str, Any]] = {}

        for t in txs:
            if t["type"] != "expense":
                continue
            cat = t["category"]
            b = t.get("allocation_bucket") or bucket_for_category(cat)
            if b not in bucket_spent:
                b = "wants"
            bucket_spent[b] += float(t["amount"])
            if cat not in cat_totals:
                cat_totals[cat] = {"category": cat, "bucket": b, "total": 0.0, "count": 0}
            cat_totals[cat]["total"] += float(t["amount"])
            cat_totals[cat]["count"] += 1

        buckets: Dict[str, BucketStatus] = {}
        for b_name in ("needs", "wants", "savings"):
            pct_target = float(alloc.get(b_name, 20.0))
            limit_amt = round(income_base * (pct_target / 100.0), 0)
            spent = round(bucket_spent[b_name], 0)
            remaining = round(limit_amt - spent, 0)
            usage_pct = round((spent / limit_amt * 100.0), 1) if limit_amt > 0 else (100.0 if spent > 0 else 0.0)
            if b_name == "savings":
                b_status = "safe"
            elif usage_pct > 100.0:
                b_status = "over"
            elif usage_pct >= 80.0:
                b_status = "warning"
            else:
                b_status = "safe"

            buckets[b_name] = BucketStatus(
                bucket=b_name,
                target_percent=pct_target,
                budget_limit=limit_amt,
                spent=spent,
                remaining=remaining,
                usage_percent=usage_pct,
                status=b_status,
            )

        breakdown = sorted(cat_totals.values(), key=lambda x: x["total"], reverse=True)
        for item in breakdown:
            item["percentage"] = round((item["total"] / total_expense * 100.0), 1) if total_expense > 0 else 0.0

        return BudgetSummaryResponse(
            period=period,
            period_label=period_label,
            monthly_income_base=income_base,
            total_income=round(total_income, 0),
            total_expense=round(total_expense, 0),
            net_cashflow=round(total_income - total_expense, 0),
            real_savings_balance=round(self._compute_real_balance(user_doc), 0),
            buckets=buckets,
            category_breakdown=breakdown,
            transaction_count=len(txs),
        )

    def get_health_score(self, user_doc: Dict[str, Any]) -> HealthScoreResponse:
        summary = self.get_budget_summary(user_doc, period="this_month")
        goals = self.list_goals(str(user_doc["_id"]), status_filter="active")

        income_base = summary.monthly_income_base
        expense = summary.total_expense
        savings_tx = summary.buckets["savings"].spent
        net_saved = max(0.0, income_base - (expense - savings_tx))

        savings_rate = round((net_saved / income_base * 100.0), 1) if income_base > 0 else 0.0
        expense_ratio = round((expense / income_base * 100.0), 1) if income_base > 0 else 0.0

        # Scoring components (total 100):
        # 1. Savings rate (max 35 pts, 20%+ = full)
        savings_pts = min(35, int(round((savings_rate / 20.0) * 35))) if income_base > 0 else 15
        # 2. Needs adherence (max 25 pts)
        needs_u = summary.buckets["needs"].usage_percent
        needs_pts = 25 if needs_u <= 100 else max(0, 25 - int((needs_u - 100) * 0.5))
        # 3. Wants adherence (max 25 pts)
        wants_u = summary.buckets["wants"].usage_percent
        wants_pts = 25 if wants_u <= 100 else max(0, 25 - int((wants_u - 100) * 0.6))
        # 4. Goal discipline (max 15 pts)
        goal_pts = 15 if len(goals) > 0 else 8

        total_score = max(0, min(100, savings_pts + needs_pts + wants_pts + goal_pts))
        if total_score >= 85:
            grade, status_label = "A", "Sangat Sehat"
        elif total_score >= 70:
            grade, status_label = "B", "Sehat"
        elif total_score >= 55:
            grade, status_label = "C", "Perlu Perhatian"
        else:
            grade, status_label = "D", "Kritis / Overbudget"

        recs: List[str] = []
        if summary.buckets["wants"].status == "over":
            over_amt = abs(summary.buckets["wants"].remaining)
            recs.append(
                f"Pengeluaran kategori Keinginan (Wants) melebihi batas {format_rupiah(over_amt)}. "
                "Kurangi jajan/hiburan non-esensial di sisa bulan ini."
            )
        if summary.buckets["needs"].status == "over":
            recs.append("Pengeluaran Kebutuhan Pokok melewati 50% pemasukan — evaluasi pos makan atau utilitas rutin.")
        if savings_rate < 20.0 and income_base > 0:
            recs.append(
                f"Rasio tabungan saat ini {savings_rate}%. Usahakan sisihkan minimal 20% "
                f"({format_rupiah(income_base * 0.2)}) di awal bulan."
            )
        if not goals:
            recs.append("Belum ada target tabungan aktif. Buat 1 target (misalnya Dana Darurat) agar menabung lebih terarah.")
        if not recs:
            recs.append("Alokasi 50/30/20 kamu sangat disiplin bulan ini! Pertahankan konsistensi menabung.")

        return HealthScoreResponse(
            score=total_score,
            grade=grade,
            status_label=status_label,
            savings_rate_percent=savings_rate,
            expense_to_income_percent=expense_ratio,
            budget_adherence_score=needs_pts + wants_pts,
            active_goals_count=len(goals),
            metrics={
                "savings_pts": savings_pts,
                "needs_pts": needs_pts,
                "wants_pts": wants_pts,
                "goal_pts": goal_pts,
                "real_savings_balance": summary.real_savings_balance,
            },
            recommendations=recs,
        )

    # ------------------------------------------------------------------
    # Excel (.xlsx) Report Export
    # ------------------------------------------------------------------
    def export_excel_bytes(self, user_doc: Dict[str, Any], period: str = "this_month") -> bytes:
        user_id = str(user_doc["_id"])
        summary = self.get_budget_summary(user_doc, period=period)
        txs = self.list_transactions(user_id, period=period, limit=1000)
        goals = self.list_goals(user_id)

        wb = Workbook()
        header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        # Sheet 1: Ringkasan
        ws1 = wb.active
        ws1.title = "Ringkasan"
        ws1.append(["Laporan Keuangan Lunance", f"Periode: {summary.period_label}"])
        ws1["A1"].font = Font(bold=True, size=14)
        ws1.append([])
        ws1.append(["Metrik", "Nilai (Rp)"])
        for cell in ws1[3]:
            cell.fill = header_fill
            cell.font = header_font
        ws1.append(["Total Pemasukan", summary.total_income])
        ws1.append(["Total Pengeluaran", summary.total_expense])
        ws1.append(["Arus Kas Bersih", summary.net_cashflow])
        ws1.append(["Saldo Tabungan Real", summary.real_savings_balance])
        ws1.append([])
        ws1.append(["Pos 50/30/20", "Target (%)", "Batas (Rp)", "Terpakai (Rp)", "Sisa (Rp)", "Status"])
        for cell in ws1[9]:
            cell.fill = header_fill
            cell.font = header_font
        for b_key, b_val in summary.buckets.items():
            ws1.append([b_key.upper(), b_val.target_percent, b_val.budget_limit, b_val.spent, b_val.remaining, b_val.status])

        # Sheet 2: Transaksi
        ws2 = wb.create_sheet("Transaksi")
        ws2.append(["Tanggal", "Tipe", "Kategori", "Alokasi", "Deskripsi", "Nominal (Rp)", "Sumber"])
        for cell in ws2[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        for t in txs:
            ws2.append([
                t.date.strftime("%Y-%m-%d %H:%M"),
                "Pemasukan" if t.type == "income" else "Pengeluaran",
                t.category,
                t.allocation_bucket,
                t.description,
                t.amount,
                t.source,
            ])

        # Sheet 3: Target Tabungan
        ws3 = wb.create_sheet("Target Tabungan")
        ws3.append(["Judul Target", "Target (Rp)", "Terkumpul (Rp)", "Progress (%)", "Status"])
        for cell in ws3[1]:
            cell.fill = header_fill
            cell.font = header_font
        for g in goals:
            ws3.append([g.title, g.target_amount, g.current_amount, g.progress_percentage, g.status])

        for ws in (ws1, ws2, ws3):
            for col in ws.columns:
                max_len = max(len(str(c.value or "")) for c in col) + 3
                ws.column_dimensions[col[0].column_letter].width = min(max_len, 42)

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()


finance_service = FinanceService()
