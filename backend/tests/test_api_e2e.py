"""End-to-end integration tests for Lunance Financial AI v2 (FastAPI + IndoBERT v2 + MongoDB + ML Forecasting)."""

from __future__ import annotations

import os
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_NAME"] = "lunance_test_db"
os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", "D:/tmp/torchinductor")
os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")

from app.core.database import db_manager
from app.core.timezone import today_wib
from app.main import app


@pytest.fixture(scope="module")
def client():
    db_manager.connect(db_name="lunance_test_db")
    # Start from a clean test database
    db = db_manager.db
    for col in ("users", "transactions", "goals", "chat_sessions", "chat_messages", "pending_actions"):
        db[col].delete_many({})

    with TestClient(app) as tc:
        yield tc

    # Clean up test database after suite finishes
    if db_manager._client is not None:
        db_manager._client.drop_database("lunance_test_db")


@pytest.fixture(scope="module")
def auth_headers(client: TestClient):
    res = client.post(
        "/api/auth/register",
        json={
            "username": "budi_tester",
            "email": "budi@lunance.app",
            "password": "password123",
            "full_name": "Budi Santoso",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Complete onboarding
    ob = client.post(
        "/api/auth/onboarding",
        headers=headers,
        json={
            "monthly_income": 4000000,
            "current_savings": 1500000,
            "occupation": "Mahasiswa",
            "budget_allocation": {"needs": 50, "wants": 30, "savings": 20},
        },
    )
    assert ob.status_code == 200, ob.text
    assert ob.json()["onboarding_completed"] is True
    return headers, token


def test_health_and_indobert_loaded(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["mongodb_connected"] is True
    assert body["indobert_loaded"] is True
    assert body["external_api"] is False


def test_auth_login_and_me(client: TestClient, auth_headers):
    headers, _ = auth_headers
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "budi_tester"
    assert me.json()["monthly_income"] == 4000000

    login = client.post(
        "/api/auth/login",
        json={"username": "budi_tester", "password": "password123"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_chat_indobert_confirmation_card_flow(client: TestClient, auth_headers):
    headers, _ = auth_headers

    # 1. Send expense message -> IndoBERT detects record_expense & returns pending_action card
    turn = client.post(
        "/api/chat/send",
        headers=headers,
        json={"message": "Abis beli es kopi susu kenangan 28k"},
    )
    assert turn.status_code == 200, turn.text
    body = turn.json()
    session_id = body["session_id"]
    bot = body["assistant_message"]
    assert bot["nlu"]["intent"] == "record_expense"
    assert bot["nlu"]["category"] == "Jajan & Kopi"
    assert bot["pending_action"] is not None
    assert bot["pending_action"]["payload"]["amount"] == 28000.0

    # 2. Confirm action via API -> saves transaction to MongoDB
    action_id = bot["pending_action"]["action_id"]
    conf = client.post(
        "/api/chat/confirm-action",
        headers=headers,
        json={"action_id": action_id},
    )
    assert conf.status_code == 200, conf.text
    assert conf.json()["status"] == "confirmed"
    assert conf.json()["saved_item"]["amount"] == 28000.0

    # 3. Send income message & test cancel flow
    turn2 = client.post(
        "/api/chat/send",
        headers=headers,
        json={"session_id": session_id, "message": "Dapet transferan nyokap 1,5jt"},
    )
    assert turn2.status_code == 200
    action_id2 = turn2.json()["assistant_message"]["pending_action"]["action_id"]
    canc = client.post(
        "/api/chat/cancel-action",
        headers=headers,
        json={"action_id": action_id2},
    )
    assert canc.status_code == 200
    assert canc.json()["status"] == "cancelled"

    # 4. Query balance & affordability via chat (grounded in MongoDB)
    bal = client.post(
        "/api/chat/send",
        headers=headers,
        json={"session_id": session_id, "message": "Saldo tabungan saya sekarang berapa?"},
    )
    assert bal.status_code == 200
    assert bal.json()["assistant_message"]["nlu"]["intent"] == "query_balance"
    assert "Rp 1.472.000" in bal.json()["assistant_message"]["content"]

    adv = client.post(
        "/api/chat/send",
        headers=headers,
        json={"session_id": session_id, "message": "Apakah saya mampu beli HP 6 juta sekarang?"},
    )
    assert adv.status_code == 200
    assert adv.json()["assistant_message"]["nlu"]["intent"] == "financial_advice"
    assert "6.000.000" in adv.json()["assistant_message"]["content"]


def test_transactions_crud_and_indobert_semantic_search(client: TestClient, auth_headers):
    headers, _ = auth_headers
    today = today_wib()

    # Seed 12 days of expenses + 1 clear anomaly spike for forecasting & anomaly tests
    sample_expenses = [
        ("Makan siang warteg", 22000, "Makanan Pokok", 14),
        ("Isi bensin motor pertalite", 20000, "Transportasi Wajib", 13),
        ("Beli nasi padang", 25000, "Makanan Pokok", 12),
        ("Beli kuota internet bulanan", 75000, "Internet & Komunikasi", 11),
        ("Makan malam ayam geprek", 24000, "Makanan Pokok", 10),
        ("Beli sabun dan sampo", 35000, "Kesehatan & Kebersihan", 9),
        ("Naik ojol ke kampus", 18000, "Transportasi Wajib", 8),
        ("Beli es teh dan gorengan", 15000, "Jajan & Kopi", 7),
        ("Print tugas kuliah", 20000, "Pendidikan", 6),
        ("Makan bakso sore", 22000, "Makanan Pokok", 5),
        ("Bayar kos bulanan", 850000, "Kos/Tempat Tinggal", 4),
        ("Beli obat flu di apotek", 32000, "Kesehatan & Kebersihan", 2),
    ]
    for desc, amt, cat, days_ago in sample_expenses:
        r = client.post(
            "/api/finance/transactions",
            headers=headers,
            json={
                "type": "expense",
                "amount": amt,
                "category": cat,
                "description": desc,
                "date": (today - timedelta(days=days_ago)).isoformat(),
            },
        )
        assert r.status_code == 201, r.text

    # Auto-categorization (omit category)
    auto_tx = client.post(
        "/api/finance/transactions",
        headers=headers,
        json={"type": "expense", "amount": 30000, "description": "Nongkrong minum latte di kafe"},
    )
    assert auto_tx.status_code == 201
    tx_id = auto_tx.json()["id"]

    # Update & delete
    upd = client.put(f"/api/finance/transactions/{tx_id}", headers=headers, json={"amount": 32000})
    assert upd.status_code == 200
    assert upd.json()["amount"] == 32000.0

    # Semantic search with IndoBERT embeddings
    sem = client.post(
        "/api/finance/transactions/semantic-search",
        headers=headers,
        json={"query": "minum kopi di kafe", "top_k": 3, "min_score": 0.2},
    )
    assert sem.status_code == 200, sem.text
    items = sem.json()
    assert len(items) >= 1
    assert items[0]["similarity_score"] > 0.5

    dele = client.delete(f"/api/finance/transactions/{tx_id}", headers=headers)
    assert dele.status_code == 200


def test_goals_budget_health_and_excel_export(client: TestClient, auth_headers):
    headers, _ = auth_headers

    g = client.post(
        "/api/finance/goals",
        headers=headers,
        json={"title": "Laptop Baru", "target_amount": 10000000, "deadline_months": 10},
    )
    assert g.status_code == 201
    goal_id = g.json()["id"]
    assert g.json()["recommended_monthly_saving"] == 1000000.0

    contrib = client.post(
        f"/api/finance/goals/{goal_id}/contribute",
        headers=headers,
        json={"amount": 500000, "record_as_transaction": True},
    )
    assert contrib.status_code == 200
    assert contrib.json()["current_amount"] == 500000.0
    assert contrib.json()["progress_percentage"] == 5.0

    summary = client.get("/api/finance/summary?period=this_month", headers=headers)
    assert summary.status_code == 200
    assert "buckets" in summary.json()
    assert set(summary.json()["buckets"].keys()) == {"needs", "wants", "savings"}

    health = client.get("/api/finance/health", headers=headers)
    assert health.status_code == 200
    assert 0 <= health.json()["score"] <= 100

    xlsx = client.get("/api/finance/export/xlsx?period=this_month", headers=headers)
    assert xlsx.status_code == 200
    assert xlsx.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(xlsx.content) > 1000


def test_forecasting_and_anomaly_detection(client: TestClient, auth_headers):
    headers, _ = auth_headers

    fc = client.get("/api/predictions/forecast?horizon_days=30", headers=headers)
    assert fc.status_code == 200, fc.text
    fc_body = fc.json()
    assert len(fc_body["daily_forecast"]) == 30
    assert len(fc_body["monthly_projections"]) == 6
    assert fc_body["projected_next_30d_expense"] > 0

    anom = client.get("/api/predictions/anomalies", headers=headers)
    assert anom.status_code == 200, anom.text
    anom_body = anom.json()
    assert anom_body["analyzed_transactions"] >= 10
    assert anom_body["anomaly_count"] >= 1  # Bayar kos 850k / setor tabungan 500k spike

    ins = client.get("/api/predictions/insights", headers=headers)
    assert ins.status_code == 200
    assert len(ins.json()["actionable_tips"]) >= 1


def test_websocket_chat_roundtrip(client: TestClient, auth_headers):
    headers, token = auth_headers
    sess = client.post("/api/chat/sessions", headers=headers, json={"title": "WS Test"})
    assert sess.status_code == 201
    session_id = sess.json()["id"]

    with client.websocket_connect(f"/ws/chat/{session_id}?token={token}") as ws:
        connected = ws.receive_json()
        assert connected["event"] == "connected"

        ws.send_json({"type": "message", "message": "Status budget 50 30 20 saya bulan ini gimana?"})
        ev1 = ws.receive_json()
        assert ev1["event"] == "typing" and ev1["is_typing"] is True
        ev2 = ws.receive_json()
        assert ev2["event"] == "typing" and ev2["is_typing"] is False
        ev3 = ws.receive_json()
        assert ev3["event"] == "chat_turn"
        assert ev3["data"]["assistant_message"]["nlu"]["intent"] == "query_budget"
