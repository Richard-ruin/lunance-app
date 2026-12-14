"""Authentication, profile, and onboarding endpoints."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, status

from ..core.security import get_current_user
from ..schemas.auth import (
    OnboardingRequest,
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserPublic,
    UserRegister,
)
from ..services.auth_service import auth_service

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister) -> TokenResponse:
    return auth_service.register(payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin) -> TokenResponse:
    return auth_service.login(payload)


@router.get("/me", response_model=UserPublic)
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)) -> UserPublic:
    return auth_service.get_profile(current_user)


@router.put("/profile", response_model=UserPublic)
def update_profile(
    payload: UserProfileUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> UserPublic:
    return auth_service.update_profile(current_user["id"], payload)


@router.post("/onboarding", response_model=UserPublic)
def complete_onboarding(
    payload: OnboardingRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> UserPublic:
    return auth_service.complete_onboarding(current_user["id"], payload)
