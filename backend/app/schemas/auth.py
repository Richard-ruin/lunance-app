"""Authentication, profile, and onboarding schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class BudgetAllocation(BaseModel):
    needs: float = Field(default=50.0, ge=0, le=100)
    wants: float = Field(default=30.0, ge=0, le=100)
    savings: float = Field(default=20.0, ge=0, le=100)


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)


class UserLogin(BaseModel):
    username: str = Field(..., min_length=1, description="Username atau email")
    password: str = Field(..., min_length=1)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    monthly_income: Optional[float] = Field(default=None, ge=0)
    current_savings: Optional[float] = Field(default=None, ge=0)
    occupation: Optional[str] = Field(default=None, max_length=80)
    budget_allocation: Optional[BudgetAllocation] = None


class OnboardingRequest(BaseModel):
    monthly_income: float = Field(..., ge=0)
    current_savings: float = Field(default=0.0, ge=0)
    occupation: Optional[str] = Field(default="Mahasiswa", max_length=80)
    budget_allocation: BudgetAllocation = Field(default_factory=BudgetAllocation)


class UserPublic(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    occupation: str = "Mahasiswa"
    monthly_income: float = 0.0
    current_savings: float = 0.0
    budget_allocation: BudgetAllocation = Field(default_factory=BudgetAllocation)
    onboarding_completed: bool = False
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic
