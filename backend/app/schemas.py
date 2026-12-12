from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Name is too short")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    name: str
    email: EmailStr


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class PatientIn(BaseModel):
    patient_name: str = Field(default="", max_length=80)
    patient_id: str = Field(default="", max_length=40)
    patient_age: int | None = Field(default=None, ge=0, le=120)
    patient_gender: Literal["", "Male", "Female", "Other"] = ""


class PredictionOut(BaseModel):
    id: str
    prediction: str
    label: str
    confidence: float
    probabilities: dict[str, float]
    uncertain: bool
    explanation: str
    explanation_source: str
    heatmap: str  # base64 JPEG
    warnings: list[str]
    patient: PatientIn
    created_at: datetime


class HistoryItem(BaseModel):
    id: str
    prediction: str
    label: str
    confidence: float
    uncertain: bool
    patient: PatientIn
    created_at: datetime
