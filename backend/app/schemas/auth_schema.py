"""Pydantic schemas for Web Authentication, RBAC roles, Profile editing, and Account Portal."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator
import re

AuthRole = Literal["member", "pro", "admin"]
AuthLocale = Literal["id", "en"]

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,40}$")
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


def normalize_phone_number(raw: Optional[str]) -> Optional[str]:
    """Normalize Indonesian / international phone numbers to digits-only (e.g. 0812 -> 62812)."""
    if raw is None:
        return None
    cleaned = re.sub(r"[\s\-\.\(\)]", "", raw.strip())
    if not cleaned:
        return None
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if cleaned.startswith("0") and len(cleaned) >= 9:
        cleaned = "62" + cleaned[1:]
    if not cleaned.isdigit() or len(cleaned) < 8 or len(cleaned) > 18:
        raise ValueError("Nomor telepon harus berisi 8 hingga 18 digit angka yang valid.")
    return cleaned


def normalize_email_optional(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip().lower()
    if not cleaned:
        return None
    if not _EMAIL_RE.match(cleaned) or len(cleaned) > 255:
        raise ValueError("Format email tidak valid.")
    return cleaned


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255, description="Username or email")
    password: str = Field(min_length=6, max_length=128)
    turnstile_token: Optional[str] = Field(default=None, max_length=4096)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    email: str = Field(min_length=5, max_length=255)
    phone_number: Optional[str] = Field(default=None, max_length=25)
    full_name: Optional[str] = Field(default=None, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    turnstile_token: Optional[str] = Field(default=None, max_length=4096)
    locale: AuthLocale = "id"

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not _USERNAME_RE.match(cleaned):
            raise ValueError("Username harus 3-40 karakter (huruf, angka, titik, garis bawah, atau hubung).")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        norm = normalize_email_optional(v)
        if not norm:
            raise ValueError("Email wajib diisi.")
        return norm

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone_number(v)


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=255)
    phone_number: Optional[str] = Field(default=None, max_length=25)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama lengkap minimal 2 karakter.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        return normalize_email_optional(v)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone_number(v)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    locale: AuthLocale = "id"


class ResendVerificationRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    turnstile_token: Optional[str] = Field(default=None, max_length=4096)
    locale: AuthLocale = "id"


class ForgotPasswordRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    turnstile_token: Optional[str] = Field(default=None, max_length=4096)
    locale: AuthLocale = "id"


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    locale: AuthLocale = "id"


class AuthAccountOut(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    full_name: str
    role: str
    role_badge: str
    is_active: bool
    email_verified: bool = True
    last_login_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AuthSessionResponse(BaseModel):
    status: str = "ok"
    token_type: str = "Bearer"
    access_token: str
    expires_in: int
    account: AuthAccountOut


class RegisterResponse(BaseModel):
    status: str = "created"
    requires_email_verification: bool = False
    email: Optional[str] = None
    message: Optional[str] = None
    token_type: str = "Bearer"
    access_token: Optional[str] = None
    expires_in: int = 0
    account: Optional[AuthAccountOut] = None


class ActionMessageResponse(BaseModel):
    status: str
    message: str
    valid: Optional[bool] = None
    cooldown_seconds: Optional[int] = None


class AuthConfigResponse(BaseModel):
    turnstile_enabled: bool = False
    turnstile_site_key: Optional[str] = None
    registration_enabled: bool = True
    email_verification_enabled: bool = False
    smtp_configured: bool = False
    roles_available: list[str] = ["member", "pro", "admin"]
