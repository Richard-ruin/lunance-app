"""Local Forecasting & Anomaly Detection Engine powered by statsmodels + scikit-learn (zero Prophet / zero external API)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

from ..core.database import get_db
from ..core.timezone import ensure_wib, format_rupiah, today_wib
from ..schemas.prediction import (
    AnomalyItem,
    AnomalyResponse,
    ForecastPoint,
    ForecastResponse,
    MonthlyProjection,
    PredictionInsightsResponse,
)
from .finance_service import finance_service


class PredictionService:
    def _load_expense_df(self, user_id: str, lookback_days: int = 180) -> pd.DataFrame:
        db = get_db()
        docs = list(db.transactions.find({"user_id": user_id, "type": "expense"}).sort("date", 1))
        if not docs:
            return pd.DataFrame(columns=["id", "date", "day", "amount", "category", "description"])

        rows = []
        for d in docs:
            dt = ensure_wib(d["date"])
            rows.append({
                "id": str(d["_id"]),
                "date": dt,
                "day": dt.date(),
                "amount": float(d["amount"]),
                "category": d["category"],
                "description": d["description"],
            })
        df = pd.DataFrame(rows)
        cutoff = today_wib() - timedelta(days=lookback_days)
        return df[df["day"] >= cutoff].reset_index(drop=True)

    def forecast_spending(self, user_doc: Dict[str, Any], horizon_days: int = 30) -> ForecastResponse:
        user_id = str(user_doc["_id"])
        df = self._load_expense_df(user_id)
        today = today_wib()

        monthly_income = float(user_doc.get("monthly_income", 0.0))
        summary = finance_service.get_budget_summary(user_doc, period="this_month")
        income_est = max(monthly_income, summary.total_income)

        if df.empty:
            daily_points = [
                ForecastPoint(
                    date=(today + timedelta(days=i)).isoformat(),
                    predicted_expense=0.0,
                    lower_bound=0.0,
                    upper_bound=0.0,
                )
                for i in range(1, horizon_days + 1)
            ]
            return ForecastResponse(
                method="baseline_empty",
                history_days=0,
                avg_daily_expense=0.0,
                projected_next_30d_expense=0.0,
                trend_direction="stabil",
                trend_change_percent=0.0,
                daily_forecast=daily_points,
                monthly_projections=[],
                summary_text="Belum ada cukup riwayat pengeluaran untuk memprediksi tren. Catat minimal beberapa transaksi terlebih dahulu.",
            )

        # Build continuous daily series
        daily = df.groupby("day")["amount"].sum()
        start_day = min(daily.index)
        full_idx = pd.date_range(start=start_day, end=today, freq="D").date
        series = pd.Series([float(daily.get(d, 0.0)) for d in full_idx], index=full_idx)
        n_days = len(series)
        avg_daily = float(series.mean())
        std_daily = float(series.std(ddof=0)) if n_days > 1 else avg_daily * 0.25

        # Choose forecasting model based on history length
        preds: np.ndarray
        method: str
        if n_days >= 14:
            try:
                model = ExponentialSmoothing(
                    series.values,
                    trend="add",
                    damped_trend=True,
                    seasonal=None,
                    initialization_method="estimated",
                ).fit(optimized=True)
                preds = np.clip(model.forecast(horizon_days), 0.0, None)
                method = "statsmodels_damped_holt_winters"
            except Exception:
                model = SimpleExpSmoothing(series.values, initialization_method="estimated").fit()
                preds = np.clip(model.forecast(horizon_days), 0.0, None)
                method = "statsmodels_simple_exp_smoothing"
        elif n_days >= 4:
            X = np.arange(n_days).reshape(-1, 1)
            y = series.values
            reg = Ridge(alpha=5.0).fit(X, y)
            future_X = np.arange(n_days, n_days + horizon_days).reshape(-1, 1)
            preds = np.clip(reg.predict(future_X), 0.0, None)
            method = "scikit_learn_ridge_trend"
        else:
            preds = np.full(horizon_days, avg_daily)
            method = "rolling_average_baseline"

        # Compute trend vs historical average
        pred_mean = float(np.mean(preds))
        if avg_daily > 0:
            change_pct = round(((pred_mean - avg_daily) / avg_daily) * 100.0, 1)
        else:
            change_pct = 0.0

        if change_pct > 5.0:
            trend_dir = "naik"
        elif change_pct < -5.0:
            trend_dir = "turun"
        else:
            trend_dir = "stabil"

        daily_points: List[ForecastPoint] = []
        margin = max(std_daily * 0.85, pred_mean * 0.15)
        for i, val in enumerate(preds, start=1):
            v = round(float(val), 0)
            daily_points.append(
                ForecastPoint(
                    date=(today + timedelta(days=i)).isoformat(),
                    predicted_expense=v,
                    lower_bound=round(max(0.0, v - margin), 0),
                    upper_bound=round(v + margin, 0),
                )
            )

        next_30d = round(float(np.sum(preds[:30])), 0)

        # 6-month cumulative savings projection
        monthly_projections: List[MonthlyProjection] = []
        running_savings = float(summary.real_savings_balance)
        for m in range(1, 7):
            future_date = today + timedelta(days=30 * m)
            month_label = future_date.strftime("%Y-%m")
            # Gently damp trend over future months
            month_exp = round(next_30d * (1.0 + (change_pct / 100.0) * 0.1 * m), 0)
            month_exp = max(0.0, month_exp)
            month_sav = round(income_est - month_exp, 0)
            running_savings = round(running_savings + month_sav, 0)
            monthly_projections.append(
                MonthlyProjection(
                    month=month_label,
                    projected_expense=month_exp,
                    projected_income=round(income_est, 0),
                    projected_savings=month_sav,
                    cumulative_savings=running_savings,
                )
            )

        summary_text = (
            f"Berdasarkan {n_days} hari riwayat ({method.replace('_', ' ')}), "
            f"rata-rata pengeluaran harianmu {format_rupiah(avg_daily)} dengan proyeksi 30 hari ke depan "
            f"sekitar {format_rupiah(next_30d)} (tren {trend_dir} {abs(change_pct)}%)."
        )

        return ForecastResponse(
            method=method,
            history_days=n_days,
            avg_daily_expense=round(avg_daily, 0),
            projected_next_30d_expense=next_30d,
            trend_direction=trend_dir,
            trend_change_percent=change_pct,
            daily_forecast=daily_points,
            monthly_projections=monthly_projections,
            summary_text=summary_text,
        )

    def detect_anomalies(self, user_doc: Dict[str, Any]) -> AnomalyResponse:
        user_id = str(user_doc["_id"])
        df = self._load_expense_df(user_id, lookback_days=180)
        n = len(df)
        if n < 5:
            return AnomalyResponse(
                method="insufficient_data",
                analyzed_transactions=n,
                anomaly_count=0,
                anomalies=[],
                summary_text="Minimal 5 transaksi pengeluaran diperlukan untuk mendeteksi anomali pengeluaran.",
            )

        amounts = df["amount"].values
        q1, q3 = np.percentile(amounts, [25, 75])
        iqr = max(q3 - q1, 1.0)
        iqr_upper = float(q3 + 1.5 * iqr)
        median_amt = float(np.median(amounts))

        # Use scikit-learn IsolationForest when >= 10 transactions, combined with IQR guard
        iso_flags = np.zeros(n, dtype=bool)
        method = "iqr_robust_detector"
        if n >= 10:
            iso = IsolationForest(contamination=0.1, random_state=42)
            preds = iso.fit_predict(amounts.reshape(-1, 1))
            iso_flags = preds == -1
            method = "scikit_learn_isolation_forest_iqr"

        anomalies: List[AnomalyItem] = []
        for idx, row in df.iterrows():
            amt = float(row["amount"])
            is_high_iqr = amt > iqr_upper and amt > median_amt * 2.0
            is_iso_high = bool(iso_flags[idx]) and amt > median_amt * 1.8
            if is_high_iqr or is_iso_high:
                baseline = max(iqr_upper, median_amt, 1.0)
                dev_pct = round(((amt - median_amt) / max(median_amt, 1.0)) * 100.0, 1)
                severity = "high" if amt >= baseline * 1.5 else "medium"
                anomalies.append(
                    AnomalyItem(
                        transaction_id=row["id"],
                        date=row["day"].isoformat(),
                        category=row["category"],
                        description=row["description"],
                        amount=round(amt, 0),
                        expected_upper=round(iqr_upper, 0),
                        deviation_percent=dev_pct,
                        severity=severity,
                        reason=(
                            f"Nominal {format_rupiah(amt)} jauh di atas pola wajar "
                            f"(median {format_rupiah(median_amt)}, batas wajar {format_rupiah(iqr_upper)})."
                        ),
                    )
                )

        anomalies.sort(key=lambda x: x.amount, reverse=True)
        if anomalies:
            summary_text = (
                f"Terdeteksi {len(anomalies)} pengeluaran tidak biasa dari {n} transaksi terakhir. "
                f"Terbesar: {anomalies[0].description} ({format_rupiah(anomalies[0].amount)})."
            )
        else:
            summary_text = f"Tidak ada anomali pengeluaran terdeteksi dari {n} transaksi terakhir — pola belanjamu konsisten."

        return AnomalyResponse(
            method=method,
            analyzed_transactions=n,
            anomaly_count=len(anomalies),
            anomalies=anomalies[:10],
            summary_text=summary_text,
        )

    def get_full_insights(self, user_doc: Dict[str, Any]) -> PredictionInsightsResponse:
        forecast = self.forecast_spending(user_doc)
        anomalies = self.detect_anomalies(user_doc)
        summary = finance_service.get_budget_summary(user_doc, period="this_month")

        tips: List[str] = []
        if forecast.trend_direction == "naik":
            tips.append(
                f"Tren pengeluaranmu naik {abs(forecast.trend_change_percent)}%. "
                "Coba tetapkan batas harian agar akhir bulan tetap aman."
            )
        elif forecast.trend_direction == "turun":
            tips.append(
                f"Mantap! Tren pengeluaranmu turun {abs(forecast.trend_change_percent)}%. "
                "Selisihnya bisa dialihkan ke target tabungan."
            )
        if anomalies.anomaly_count > 0:
            tips.append(
                f"Periksa kembali {anomalies.anomaly_count} transaksi anomali agar tidak mengganggu target bulanan."
            )
        if summary.category_breakdown:
            top_cat = summary.category_breakdown[0]
            tips.append(
                f"Pos pengeluaran terbesar bulan ini adalah {top_cat['category']} "
                f"({format_rupiah(top_cat['total'])}, {top_cat['percentage']}% dari total)."
            )
        if not tips:
            tips.append("Catat transaksi harianmu secara rutin agar prediksi IndoBERT + ML semakin akurat.")

        return PredictionInsightsResponse(
            forecast=forecast,
            anomalies=anomalies,
            top_categories=summary.category_breakdown[:5],
            actionable_tips=tips,
        )


prediction_service = PredictionService()
