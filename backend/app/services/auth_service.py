"""Authentication, profile management, and onboarding service."""

from __future__ import annotations

from typing import Any, Dict

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from ..core.database import get_db
from ..core.security import create_access_token, hash_password, verify_password
from ..core.timezone import ensure_wib, now_wib
from ..schemas.auth import (
    BudgetAllocation,
    OnboardingRequest,
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserPublic,
    UserRegister,
)


def _serialize_user(doc: Dict[str, Any]) -> UserPublic:
    alloc = doc.get("budget_allocation") or {"needs": 50.0, "wants": 30.0, "savings": 20.0}
    return UserPublic(
        id=str(doc["_id"]),
        username=doc["username"],
        email=doc["email"],
        full_name=doc.get("full_name", doc["username"]),
        occupation=doc.get("occupation", "Mahasiswa"),
        monthly_income=float(doc.get("monthly_income", 0.0)),
        current_savings=float(doc.get("current_savings", 0.0)),
        budget_allocation=BudgetAllocation(**alloc),
        onboarding_completed=bool(doc.get("onboarding_completed", False)),
        created_at=ensure_wib(doc.get("created_at") or now_wib()),
    )


class AuthService:
    def register(self, data: UserRegister) -> TokenResponse:
        db = get_db()
        now = now_wib()
        doc = {
            "username": data.username.strip().lower(),
            "email": data.email.strip().lower(),
            "full_name": data.full_name.strip(),
            "password_hash": hash_password(data.password),
            "occupation": "Mahasiswa",
            "monthly_income": 0.0,
            "current_savings": 0.0,
            "budget_allocation": {"needs": 50.0, "wants": 30.0, "savings": 20.0},
            "onboarding_completed": False,
            "created_at": now,
            "updated_at": now,
        }
        try:
            res = db.users.insert_one(doc)
        except DuplicateKeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username atau email sudah terdaftar.",
            ) from exc

        doc["_id"] = res.inserted_id
        user_pub = _serialize_user(doc)
        token = create_access_token(user_pub.id, user_pub.username)
        return TokenResponse(access_token=token, user=user_pub)

    def login(self, data: UserLogin) -> TokenResponse:
        db = get_db()
        ident = data.username.strip().lower()
        user = db.users.find_one({"$or": [{"username": ident}, {"email": ident}]})
        if not user or not verify_password(data.password, user.get("password_hash", "")):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Username/email atau password salah.",
            )

        # Upgrade legacy bcrypt hashes transparently to Argon2id on successful login
        if user.get("password_hash", "").startswith(("$2a$", "$2b$", "$2y$")):
            db.users.update_one(
                {"_id": user["_id"]},
                {"$set": {"password_hash": hash_password(data.password), "updated_at": now_wib()}},
            )

        user_pub = _serialize_user(user)
        token = create_access_token(user_pub.id, user_pub.username)
        return TokenResponse(access_token=token, user=user_pub)

    def get_profile(self, user_doc: Dict[str, Any]) -> UserPublic:
        return _serialize_user(user_doc)

    def update_profile(self, user_id: str, data: UserProfileUpdate) -> UserPublic:
        db = get_db()
        updates: Dict[str, Any] = {"updated_at": now_wib()}
        if data.full_name is not None:
            updates["full_name"] = data.full_name.strip()
        if data.monthly_income is not None:
            updates["monthly_income"] = float(data.monthly_income)
        if data.current_savings is not None:
            updates["current_savings"] = float(data.current_savings)
        if data.occupation is not None:
            updates["occupation"] = data.occupation.strip()
        if data.budget_allocation is not None:
            total = (
                data.budget_allocation.needs
                + data.budget_allocation.wants
                + data.budget_allocation.savings
            )
            if abs(total - 100.0) > 0.5:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Total alokasi budget (needs + wants + savings) harus 100%.",
                )
            updates["budget_allocation"] = data.budget_allocation.model_dump()

        db.users.update_one({"_id": ObjectId(user_id)}, {"$set": updates})
        updated = db.users.find_one({"_id": ObjectId(user_id)})
        return _serialize_user(updated)

    def complete_onboarding(self, user_id: str, data: OnboardingRequest) -> UserPublic:
        db = get_db()
        total = (
            data.budget_allocation.needs
            + data.budget_allocation.wants
            + data.budget_allocation.savings
        )
        if abs(total - 100.0) > 0.5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Total alokasi budget (needs + wants + savings) harus 100%.",
            )
        updates = {
            "monthly_income": float(data.monthly_income),
            "current_savings": float(data.current_savings),
            "occupation": (data.occupation or "Mahasiswa").strip(),
            "budget_allocation": data.budget_allocation.model_dump(),
            "onboarding_completed": True,
            "updated_at": now_wib(),
        }
        db.users.update_one({"_id": ObjectId(user_id)}, {"$set": updates})
        updated = db.users.find_one({"_id": ObjectId(user_id)})
        return _serialize_user(updated)


auth_service = AuthService()
