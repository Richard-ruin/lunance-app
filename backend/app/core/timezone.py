"""WIB (UTC+7 / Asia/Jakarta) timezone, period range, and Rupiah formatting helpers."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Tuple

WIB = timezone(timedelta(hours=7))


def now_wib() -> datetime:
    return datetime.now(WIB)


def today_wib() -> date:
    return now_wib().date()


def ensure_wib(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=WIB)
    return dt.astimezone(WIB)


def parse_date_or_now(date_str: str | None) -> datetime:
    if not date_str:
        return now_wib()
    cleaned = date_str.strip()
    try:
        if len(cleaned) == 10:
            d = date.fromisoformat(cleaned)
            now = now_wib()
            return datetime.combine(d, now.time().replace(microsecond=0), tzinfo=WIB)
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return ensure_wib(dt)
    except ValueError:
        return now_wib()


def get_period_range(period: str = "this_month") -> Tuple[datetime, datetime, str]:
    """Return (start_dt, end_dt, human_label_id) in WIB."""
    now = now_wib()
    today = now.date()

    if period == "today":
        start = datetime.combine(today, time.min, tzinfo=WIB)
        end = datetime.combine(today, time.max, tzinfo=WIB)
        return start, end, "hari ini"

    if period == "yesterday":
        y = today - timedelta(days=1)
        start = datetime.combine(y, time.min, tzinfo=WIB)
        end = datetime.combine(y, time.max, tzinfo=WIB)
        return start, end, "kemarin"

    if period == "this_week":
        monday = today - timedelta(days=today.weekday())
        start = datetime.combine(monday, time.min, tzinfo=WIB)
        end = datetime.combine(today, time.max, tzinfo=WIB)
        return start, end, "minggu ini"

    if period == "last_month":
        first_this = today.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        first_prev = last_prev.replace(day=1)
        start = datetime.combine(first_prev, time.min, tzinfo=WIB)
        end = datetime.combine(last_prev, time.max, tzinfo=WIB)
        return start, end, "bulan lalu"

    # Default: this_month
    first_this = today.replace(day=1)
    start = datetime.combine(first_this, time.min, tzinfo=WIB)
    end = datetime.combine(today, time.max, tzinfo=WIB)
    return start, end, "bulan ini"


def format_rupiah(amount: float | int) -> str:
    sign = "-" if amount < 0 else ""
    rounded = int(round(abs(float(amount))))
    formatted = f"{rounded:,}".replace(",", ".")
    return f"{sign}Rp {formatted}"
