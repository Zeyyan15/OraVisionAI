"""
OraVisionAI — In-Process OTP & Password Reset Challenge Store

Manages hashed 6-digit email OTP challenges and single-use password reset tokens.
Operates in-process (matching the single-worker Uvicorn runtime contract).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import math
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.services.email_service import OtpPurpose


@dataclass
class _OtpChallenge:
    salt: str
    code_hash: str
    expires_at: float
    resend_available_at: float
    attempts: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class _ResetTokenEntry:
    email: str
    uid: str
    expires_at: float


def _hash_code(salt: str, code: str) -> str:
    return hashlib.sha256(f"{salt}:{code}".encode("utf-8")).hexdigest()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class OtpAuthStore:
    """Thread/async-safe store for OTP challenges and password reset tokens."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._challenges: Dict[Tuple[OtpPurpose, str], _OtpChallenge] = {}
        self._reset_tokens: Dict[str, _ResetTokenEntry] = {}

    def _prune_expired_sync(self, now: float) -> None:
        expired_challenges = [
            key for key, ch in self._challenges.items() if ch.expires_at <= now
        ]
        for key in expired_challenges:
            del self._challenges[key]

        expired_tokens = [
            key for key, tok in self._reset_tokens.items() if tok.expires_at <= now
        ]
        for key in expired_tokens:
            del self._reset_tokens[key]

    async def issue_otp(
        self,
        purpose: OtpPurpose,
        email: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, int, int]:
        """
        Issue a new 6-digit OTP for (purpose, email), enforcing resend cooldown.

        Returns:
            (otp_code, expires_in_seconds, resend_cooldown_seconds)
        """
        settings = get_settings()
        ttl = max(60, settings.otp_expiry_seconds)
        cooldown = max(5, settings.otp_resend_cooldown_seconds)
        now = time.time()
        key = (purpose, email.strip().lower())

        async with self._lock:
            self._prune_expired_sync(now)
            existing = self._challenges.get(key)
            if existing is not None and now < existing.resend_available_at:
                retry_after = max(1, int(math.ceil(existing.resend_available_at - now)))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {retry_after} seconds before requesting another verification code.",
                    headers={"Retry-After": str(retry_after)},
                )

            otp_code = f"{secrets.randbelow(1_000_000):06d}"
            salt = secrets.token_hex(16)
            self._challenges[key] = _OtpChallenge(
                salt=salt,
                code_hash=_hash_code(salt, otp_code),
                expires_at=now + ttl,
                resend_available_at=now + cooldown,
                attempts=0,
                metadata=dict(metadata or {}),
            )

        return otp_code, ttl, cooldown

    async def rollback_otp(self, purpose: OtpPurpose, email: str) -> None:
        """Clear a pending OTP challenge if email delivery failed."""
        key = (purpose, email.strip().lower())
        async with self._lock:
            self._challenges.pop(key, None)

    async def verify_otp(
        self,
        purpose: OtpPurpose,
        email: str,
        otp_code: str,
    ) -> Dict[str, Any]:
        """
        Verify and consume an OTP challenge.

        Returns the stored metadata dictionary on success.
        """
        settings = get_settings()
        max_attempts = max(1, settings.otp_max_attempts)
        now = time.time()
        key = (purpose, email.strip().lower())

        async with self._lock:
            self._prune_expired_sync(now)
            challenge = self._challenges.get(key)
            if challenge is None or challenge.expires_at <= now:
                self._challenges.pop(key, None)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Verification code has expired or was not requested. Please request a new code.",
                )

            candidate_hash = _hash_code(challenge.salt, otp_code.strip())
            if not hmac.compare_digest(candidate_hash, challenge.code_hash):
                challenge.attempts += 1
                remaining = max_attempts - challenge.attempts
                if remaining <= 0:
                    self._challenges.pop(key, None)
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many incorrect verification attempts. Please request a new code.",
                    )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
                )

            metadata = dict(challenge.metadata)
            self._challenges.pop(key, None)
            return metadata

    async def issue_reset_token(self, email: str, uid: str) -> Tuple[str, int]:
        """Issue a short-lived single-use password reset token after OTP verification."""
        settings = get_settings()
        ttl = max(60, settings.password_reset_token_expiry_seconds)
        now = time.time()
        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        normalized = email.strip().lower()

        async with self._lock:
            self._prune_expired_sync(now)
            # Invalidate any prior reset token for the same email.
            stale_keys = [
                k for k, entry in self._reset_tokens.items() if entry.email == normalized
            ]
            for k in stale_keys:
                del self._reset_tokens[k]

            self._reset_tokens[token_hash] = _ResetTokenEntry(
                email=normalized,
                uid=uid,
                expires_at=now + ttl,
            )

        return raw_token, ttl

    async def consume_reset_token(self, email: str, reset_token: str) -> str:
        """Validate and consume a password reset token, returning the Firebase UID."""
        now = time.time()
        normalized = email.strip().lower()
        token_hash = _hash_token(reset_token.strip())

        async with self._lock:
            self._prune_expired_sync(now)
            entry = self._reset_tokens.get(token_hash)
            if (
                entry is None
                or entry.expires_at <= now
                or not hmac.compare_digest(entry.email, normalized)
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password reset session has expired or is invalid. Please verify a new code.",
                )

            self._reset_tokens.pop(token_hash, None)
            return entry.uid

    def clear(self) -> None:
        """Reset all stored OTPs and reset tokens (for tests)."""
        self._challenges.clear()
        self._reset_tokens.clear()


otp_auth_store = OtpAuthStore()
