"""Single source of truth for Lunance v2 IndoBERT NLU taxonomy (Intents & 50/30/20 Categories)."""

from typing import Dict, List

INTENT_LABELS: List[str] = [
    "record_income",
    "record_expense",
    "create_goal",
    "query_balance",
    "query_spending",
    "query_budget",
    "query_health",
    "manage_goal",
    "financial_advice",
    "chitchat",
]

INTENT_DESCRIPTIONS: Dict[str, str] = {
    "record_income": "Mencatat pemasukan baru (gaji, uang saku, freelance, beasiswa, bonus)",
    "record_expense": "Mencatat pengeluaran baru (makan, kos, jajan, transport, belanja, tagihan)",
    "create_goal": "Membuat target tabungan atau rencana pembelian barang baru",
    "query_balance": "Menanyakan total saldo, uang tersisa, atau total tabungan saat ini",
    "query_spending": "Menanyakan riwayat atau total pengeluaran/pemasukan pada periode tertentu",
    "query_budget": "Menanyakan status atau performa alokasi budget 50/30/20",
    "query_health": "Menanyakan kesehatan keuangan, skor finansial, analisis, atau prediksi cashflow",
    "manage_goal": "Melihat daftar/progress, mengubah nominal/deadline, atau menghapus target tabungan",
    "financial_advice": "Meminta saran keuangan, tips hemat, atau simulasi kemampuan beli barang",
    "chitchat": "Sapaan, terima kasih, bantuan penggunaan, atau obrolan non-keuangan",
}

CATEGORY_DEFINITIONS: Dict[str, Dict[str, str]] = {
    # INCOME
    "Uang Saku/Kiriman Ortu": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Kiriman rutin atau uang saku dari orang tua/keluarga",
    },
    "Gaji/Part-time": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Gaji bulanan, upah part-time, magang, atau kerja shift",
    },
    "Freelance/Project": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Penghasilan dari proyek lepas, desain, coding, ngajar/les",
    },
    "Beasiswa": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Dana beasiswa, KIP, atau bantuan pendidikan",
    },
    "Bisnis/Jualan": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Omzet atau profit jualan, online shop, reseller",
    },
    "Hadiah/Bonus": {
        "budget_type": "income",
        "transaction_type": "income",
        "description": "Bonus, THR, cashback, refund, atau hadiah uang",
    },
    # NEEDS (50%)
    "Kos/Tempat Tinggal": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "Sewa kos, kontrakan, listrik, air, token PLN, laundry pokok",
    },
    "Makanan Pokok": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "Makan harian, warteg, sembako, beras, telur, sayur, bahan masak",
    },
    "Transportasi Wajib": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "Bensin, angkot, KRL, TransJakarta, ojol ke kampus/kantor, parkir",
    },
    "Pendidikan": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "UKT, SPP, buku kuliah, fotokopi, print tugas, kursus, praktikum",
    },
    "Internet & Komunikasi": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "Kuota internet, pulsa, WiFi bulanan, paket data",
    },
    "Kesehatan & Kebersihan": {
        "budget_type": "needs",
        "transaction_type": "expense",
        "description": "Obat, dokter, klinik, BPJS, sabun, sampo, kebutuhan mandi/bersih",
    },
    # WANTS (30%)
    "Jajan & Kopi": {
        "budget_type": "wants",
        "transaction_type": "expense",
        "description": "Kopi kekinian, boba, snack, GoFood/GrabFood, martabak, dessert",
    },
    "Hiburan & Sosial": {
        "budget_type": "wants",
        "transaction_type": "expense",
        "description": "Bioskop, nongkrong cafe, game, Netflix, Spotify, konser, liburan",
    },
    "Pakaian & Gaya": {
        "budget_type": "wants",
        "transaction_type": "expense",
        "description": "Baju, sepatu, tas, skincare/makeup, aksesoris, potong rambut gaya",
    },
    "Target Tabungan Barang": {
        "budget_type": "wants",
        "transaction_type": "savings_goal",
        "description": "Target menabung untuk membeli barang tertentu (laptop, HP, motor, dll)",
    },
    # SAVINGS (20%)
    "Tabungan & Dana Darurat": {
        "budget_type": "savings",
        "transaction_type": "expense",
        "description": "Setoran tabungan rutin, dana darurat, deposito",
    },
    "Investasi": {
        "budget_type": "savings",
        "transaction_type": "expense",
        "description": "Reksadana, saham, SBN, emas, obligasi, instrumen investasi",
    },
}

CATEGORY_LABELS: List[str] = list(CATEGORY_DEFINITIONS.keys())


def get_budget_type(category_name: str) -> str:
    """Return 'income', 'needs', 'wants', or 'savings' for a category name."""
    info = CATEGORY_DEFINITIONS.get(category_name)
    if info:
        return info["budget_type"]
    lower = (category_name or "").lower()
    if any(k in lower for k in ("gaji", "saku", "beasiswa", "freelance", "bisnis", "bonus", "income")):
        return "income"
    if any(k in lower for k in ("tabung", "darurat", "invest", "saving")):
        return "savings"
    if any(k in lower for k in ("jajan", "hiburan", "pakaian", "wants", "target")):
        return "wants"
    return "needs"


CATEGORY_TO_BUCKET: Dict[str, str] = {
    name: meta["budget_type"] for name, meta in CATEGORY_DEFINITIONS.items()
}

INCOME_CATEGORIES = {
    name for name, meta in CATEGORY_DEFINITIONS.items() if meta["budget_type"] == "income"
}

bucket_for_category = get_budget_type

