"""Deterministic Indonesian financial entity extractor (amounts, dates, durations, items, goal actions)."""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, Optional


MONTH_MAP: Dict[str, int] = {
    "januari": 1, "jan": 1,
    "februari": 2, "feb": 2,
    "maret": 3, "mar": 3,
    "april": 4, "apr": 4,
    "mei": 5,
    "juni": 6, "jun": 6,
    "juli": 7, "jul": 7,
    "agustus": 8, "agu": 8, "ags": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10,
    "november": 11, "nov": 11,
    "desember": 12, "des": 12,
}

SLANG_AMOUNTS: Dict[str, float] = {
    "seceng": 1_000.0,
    "goceng": 5_000.0,
    "ceban": 10_000.0,
    "noban": 20_000.0,
    "goban": 50_000.0,
    "cepek": 100_000.0,
    "sejuta": 1_000_000.0,
    "setengah juta": 500_000.0,
    "seratus ribu": 100_000.0,
    "dua ratus ribu": 200_000.0,
    "lima ratus ribu": 500_000.0,
    "lima puluh ribu": 50_000.0,
}


@dataclass
class ExtractedEntities:
    amount: Optional[float] = None
    date_iso: Optional[str] = None
    period: Optional[str] = None  # today, week, month, last_month, year, all
    duration_months: Optional[int] = None
    target_date_iso: Optional[str] = None
    goal_action: Optional[str] = None  # list, update, delete, progress
    item_name: Optional[str] = None
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IndonesianEntityExtractor:
    """Extracts structured financial entities from casual and formal Indonesian text."""

    # Multipliers: juta/jt/m, ribu/rb/rebu/k, miliar/milyar
    _SCALED_PATTERN = re.compile(
        r"(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(juta|jt|miliar|milyar|ribu|rb|rebu|k)\b",
        re.IGNORECASE,
    )
    # Dotted Indonesian thousands: 1.500.000 or 25.000
    _THOUSANDS_PATTERN = re.compile(
        r"(?:rp\.?\s*)?(\d{1,3}(?:\.\d{3})+)(?!\d)",
        re.IGNORECASE,
    )
    # Explicit Rp followed by digits: Rp 50000 or Rp50000
    _RP_PLAIN_PATTERN = re.compile(
        r"rp\.?\s*(\d{3,10})(?!\d)",
        re.IGNORECASE,
    )
    # Bare number >= 1000 that is NOT a calendar year (1990-2035) or date component
    _PLAIN_NUMBER_PATTERN = re.compile(
        r"(?<![/\-\d])(\d{4,10})(?![/\-\d])"
    )

    def extract(self, text: str, reference_time: Optional[datetime] = None) -> ExtractedEntities:
        now = reference_time or datetime.now()
        clean = text.strip()
        lower = clean.lower()

        amount = self.extract_amount(lower)
        period = self.extract_period(lower)
        date_iso = self.extract_transaction_date(lower, now)
        duration_months, target_date_iso = self.extract_target_timeline(lower, now)
        goal_action = self.extract_goal_action(lower)
        item_name = self.extract_item_name(clean)
        description = self.build_description(clean)

        return ExtractedEntities(
            amount=amount,
            date_iso=date_iso,
            period=period,
            duration_months=duration_months,
            target_date_iso=target_date_iso,
            goal_action=goal_action,
            item_name=item_name,
            description=description,
        )

    def extract_amount(self, lower: str) -> Optional[float]:
        # 1. Check scaled Indonesian amounts first (e.g., 2.5 juta, 50rb, 15k)
        match = self._SCALED_PATTERN.search(lower)
        if match:
            raw_num = match.group(1).replace(",", ".")
            unit = match.group(2).lower()
            try:
                val = float(raw_num)
            except ValueError:
                val = 0.0
            if unit in ("miliar", "milyar"):
                return val * 1_000_000_000
            if unit in ("juta", "jt"):
                return val * 1_000_000
            if unit in ("ribu", "rb", "rebu", "k"):
                return val * 1_000

        # 2. Dotted Indonesian thousands (e.g., 1.500.000 or 25.000)
        match = self._THOUSANDS_PATTERN.search(lower)
        if match:
            digits = match.group(1).replace(".", "")
            val = float(digits)
            if val >= 500:
                return val

        # 3. Explicit Rp prefix (e.g., Rp 50000)
        match = self._RP_PLAIN_PATTERN.search(lower)
        if match:
            return float(match.group(1))

        # 4. Slang words (goceng, ceban, sejuta, etc.)
        for slang, val in SLANG_AMOUNTS.items():
            if re.search(rf"\b{re.escape(slang)}\b", lower):
                return val

        # 5. Plain integer >= 1000 excluding likely years (2020-2035)
        for match in self._PLAIN_NUMBER_PATTERN.finditer(lower):
            val = int(match.group(1))
            if 1990 <= val <= 2035:
                continue
            if val >= 1000:
                return float(val)

        return None

    def extract_period(self, lower: str) -> Optional[str]:
        if any(k in lower for k in ("hari ini", "tadi", "barusan")):
            return "today"
        if "kemarin" in lower:
            return "yesterday"
        if "minggu lalu" in lower:
            return "last_week"
        if "minggu ini" in lower:
            return "week"
        if "bulan lalu" in lower or "bulan kemarin" in lower:
            return "last_month"
        if "bulan ini" in lower or "bulanan" in lower:
            return "month"
        if "tahun ini" in lower:
            return "year"
        if any(k in lower for k in ("semua", "keseluruhan", "total")):
            return "all"
        return None

    def extract_transaction_date(self, lower: str, now: datetime) -> str:
        if "kemarin lusa" in lower or "2 hari lalu" in lower:
            return (now - timedelta(days=2)).date().isoformat()
        if "kemarin" in lower:
            return (now - timedelta(days=1)).date().isoformat()

        # Explicit DD/MM/YYYY or DD-MM-YYYY
        m = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", lower)
        if m:
            try:
                dt = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                return dt.date().isoformat()
            except ValueError:
                pass

        return now.date().isoformat()

    def extract_target_timeline(self, lower: str, now: datetime) -> tuple[Optional[int], Optional[str]]:
        # "dalam 6 bulan" / "6 bulan lagi"
        m = re.search(r"(?:dalam\s+)?(\d{1,2})\s*(?:bulan|bln)\b", lower)
        if m:
            months = max(1, int(m.group(1)))
            target = (now + timedelta(days=months * 30)).date().isoformat()
            return months, target

        # "dalam 2 tahun" / "1 tahun lagi"
        m = re.search(r"(?:dalam\s+)?(\d{1,2})\s*(?:tahun|thn)\b", lower)
        if m:
            months = max(1, int(m.group(1)) * 12)
            target = (now + timedelta(days=months * 30)).date().isoformat()
            return months, target

        # "Desember 2027"
        for month_name, month_num in MONTH_MAP.items():
            m = re.search(rf"\b{month_name}\s+(\d{{4}})\b", lower)
            if m:
                year = int(m.group(1))
                try:
                    target_dt = datetime(year, month_num, 28)
                    months = max(1, round((target_dt - now).days / 30))
                    return months, target_dt.date().isoformat()
                except ValueError:
                    pass

        return None, None

    def extract_goal_action(self, lower: str) -> Optional[str]:
        if any(k in lower for k in ("hapus", "delete", "buang", "batalkan", "hilangkan")):
            return "delete"
        if any(k in lower for k in ("ubah", "ganti", "edit", "update", "revisi", "naikkan", "turunkan")):
            return "update"
        if any(k in lower for k in ("progress", "progres", "kemajuan", "sampai mana", "kurang berapa")):
            return "progress"
        if any(k in lower for k in ("daftar", "list", "lihat", "tampilkan", "semua target", "target saya")):
            return "list"
        return None

    def extract_item_name(self, text: str) -> Optional[str]:
        patterns = [
            r"(?:buat|untuk|beli|punya|target|goal|hapus target|ubah target|edit target)\s+(?:beli\s+)?([a-zA-Z0-9\s\-]{2,35}?)(?:\s+(?:seharga|harga|jadi|menjadi|rp|sebesar|\d|dalam|bulan|tahun)|\?|$)",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                candidate = m.group(1).strip(" .,!?-")
                # Filter out generic filler words
                if candidate.lower() not in ("saya", "aku", "ku", "tabungan", "uang", "barang", "ini", "itu", "yang"):
                    return candidate.title()
        return None

    def build_description(self, text: str) -> str:
        # Clean excessive whitespace while preserving natural description
        cleaned = re.sub(r"\s+", " ", text).strip()
        return cleaned[:160]
