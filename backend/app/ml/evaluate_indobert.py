"""End-to-end unseen test suite & latency benchmark for Lunance v2 IndoBERT Financial NLU Engine."""

from __future__ import annotations

import json
import os
import statistics
from pathlib import Path
from typing import List, Tuple

from .indobert_engine import IndoBERTFinancialEngine


UNSEEN_TESTS: List[Tuple[str, str]] = [
    # Income
    ("Alhamdulillah dapet transferan dari nyokap 1,5jt buat bulanan", "record_income"),
    ("Gaji magang bulan ini baru masuk 2.5 juta", "record_income"),
    ("Dapet fee desain poster 250rb dari temen", "record_income"),
    ("Beasiswa kampus cair 3 juta hari ini", "record_income"),
    # Expense
    ("Barusan bayar kosan 850rb", "record_expense"),
    ("Abis beli es kopi susu kenangan 28k", "record_expense"),
    ("Makan siang di warteg habis 18 ribu", "record_expense"),
    ("Isi bensin pertalite motor ceban", "record_expense"),
    ("Top up reksadana pasar uang 300rb", "record_expense"),
    # Create Goal
    ("Pengen nabung buat beli laptop baru 12 juta dalam 10 bulan", "create_goal"),
    ("Mau bikin target tabungan dana darurat 5 juta", "create_goal"),
    # Queries (must NOT be confused with record_expense/income!)
    ("Saldo tabungan saya sekarang tinggal berapa?", "query_balance"),
    ("Berapa total pengeluaran jajan saya bulan ini?", "query_spending"),
    ("Status budget 50 30 20 saya bulan ini gimana?", "query_budget"),
    ("Kesehatan keuangan saya sekarang sehat atau boros?", "query_health"),
    # Manage Goal (must NOT be confused with create_goal!)
    ("Lihat daftar semua target tabungan saya", "manage_goal"),
    ("Ubah target laptop jadi 15 juta", "manage_goal"),
    ("Hapus target tabungan kamera", "manage_goal"),
    # Financial Advice
    ("Apakah saya mampu beli HP 6 juta sekarang?", "financial_advice"),
    ("Kasih tips hemat makan buat anak kos dong", "financial_advice"),
    # Chitchat
    ("Halo luna, kamu bisa bantu apa saja?", "chitchat"),
    ("Makasih banyak ya luna", "chitchat"),
]


def main():
    os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")
    engine = IndoBERTFinancialEngine()
    assert engine.models_loaded, "Models failed to load!"

    # Warmup
    engine.analyze("tes warmup")

    correct = 0
    latencies = []
    details = []

    for text, expected in UNSEEN_TESTS:
        res = engine.analyze(text)
        ok = res.intent == expected
        if ok:
            correct += 1
        latencies.append(res.latency_ms)
        details.append({
            "text": text,
            "expected": expected,
            "predicted": res.intent,
            "confidence": res.intent_confidence,
            "category": res.category,
            "budget_type": res.budget_type,
            "amount": res.entities.get("amount"),
            "ok": ok,
            "latency_ms": res.latency_ms,
        })
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {res.intent:<17} ({res.intent_confidence:.2f}) | cat={str(res.category):<24} | amt={res.entities.get('amount')} | {res.latency_ms:5.1f}ms | {text}")

    # Test semantic search with IndoBERT embeddings
    corpus = [
        "Bayar kos bulanan 850 ribu",
        "Beli kopi susu kenangan 28rb",
        "Gaji freelance desain logo 500rb",
        "Beli obat flu di apotek 35rb",
        "Top up reksadana pasar uang 300rb",
    ]
    sem_hits = engine.semantic_search("pengeluaran ngopi dan minuman", corpus, top_k=2)

    acc = correct / len(UNSEEN_TESTS)
    median_ms = round(statistics.median(latencies), 2)
    p95_ms = round(sorted(latencies)[int(len(latencies) * 0.95)], 2)

    print("\n" + "=" * 60)
    print(f"Unseen Intent Accuracy : {correct}/{len(UNSEEN_TESTS)} ({acc:.1%})")
    print(f"Median Latency         : {median_ms} ms | P95: {p95_ms} ms")
    print(f"Semantic Search Top-2  : {[(corpus[i], s) for i, s in sem_hits]}")
    print("=" * 60)

    out_path = Path("models/indobert-financial-v2/unseen_benchmark.json")
    out_path.write_text(
        json.dumps(
            {
                "unseen_accuracy": round(acc, 4),
                "correct": correct,
                "total": len(UNSEEN_TESTS),
                "median_latency_ms": median_ms,
                "p95_latency_ms": p95_ms,
                "semantic_search_demo": [{"text": corpus[i], "score": s} for i, s in sem_hits],
                "details": details,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
