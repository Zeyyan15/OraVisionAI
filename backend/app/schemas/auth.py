"""
OraVisionAI — Authentication & OTP Pydantic Schemas
"""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
OTP_PATTERN = re.compile(r"^\d{6}$")


def normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 255 or not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


def validate_password_strength(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"[0-9]", password):
        raise ValueError("Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must include at least one special character.")
    return password


class AuthIdentityResponse(BaseModel):
    authenticated: bool
    firebase_uid: str
    email: Optional[str] = None
    email_verified: bool = False


class RegisterSendOtpRequest(BaseModel):
    email: str = Field(..., max_length=255)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        return normalize_email(v)


class RegisterVerifyOtpRequest(BaseModel):
    email: str = Field(..., max_length=255)
    otp: str = Field(..., min_length=6, max_length=6)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="patient")
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        return normalize_email(v)

    @field_validator("otp")
    @classmethod
    def _validate_otp(cls, v: str) -> str:
        cleaned = v.strip()
        if not OTP_PATTERN.match(cleaned):
            raise ValueError("Verification code must be a 6-digit number.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _validate_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @field_validator("first_name", "last_name")
    @classmethod
    def _validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty.")
        return cleaned


class PasswordResetSendOtpRequest(BaseModel):
    email: str = Field(..., max_length=255)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        return normalize_email(v)


class PasswordResetVerifyOtpRequest(BaseModel):
    email: str = Field(..., max_length=255)
    otp: str = Field(..., min_length=6, max_length=6)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        return normalize_email(v)

    @field_validator("otp")
    @classmethod
    def _validate_otp(cls, v: str) -> str:
        cleaned = v.strip()
        if not OTP_PATTERN.match(cleaned):
            raise ValueError("Verification code must be a 6-digit number.")
        return cleaned


class PasswordResetConfirmRequest(BaseModel):
    email: str = Field(..., max_length=255)
    reset_token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        return normalize_email(v)

    @field_validator("new_password")
    @classmethod
    def _validate_password(cls, v: str) -> str:
        return validate_password_strength(v)


class OtpSentResponse(BaseModel):
    message: str
    email: str
    expires_in_seconds: int
    resend_cooldown_seconds: int


class PasswordResetVerifyResponse(BaseModel):
    verified: bool
    reset_token: str
    expires_in_seconds: int


class AuthMessageResponse(BaseModel):
    message: str
