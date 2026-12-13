"""
OraVisionAI — Authentication API Endpoints

Provides endpoints for:
- Inspecting authenticated user identity (/api/auth/me)
- Email OTP registration verification via SMTP (/api/auth/register/*)
- Email OTP password reset & new password confirmation via SMTP (/api/auth/password-reset/*)
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from firebase_admin import auth as firebase_auth
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import FirebaseUser, get_current_firebase_user
from app.core.config import get_settings
from app.core.firebase import (
    create_firebase_user,
    delete_firebase_user,
    get_firebase_user_by_email,
    update_firebase_user_password,
)
from app.core.security import enforce_rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthIdentityResponse,
    AuthMessageResponse,
    OtpSentResponse,
    PasswordResetConfirmRequest,
    PasswordResetSendOtpRequest,
    PasswordResetVerifyOtpRequest,
    PasswordResetVerifyResponse,
    RegisterSendOtpRequest,
    RegisterVerifyOtpRequest,
)
from app.schemas.user import UserResponse
from app.services.email_service import EmailServiceError, send_otp_email
from app.services.otp_auth_service import otp_auth_store
from app.services.user_service import UserService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _require_email_configured() -> None:
    settings = get_settings()
    if not settings.smtp_username.strip() or not settings.smtp_password.get_secret_value().strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email verification service is not configured on this server. Please set SMTP_USERNAME and SMTP_PASSWORD.",
        )


async def _find_db_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    stmt = select(User).where(func.lower(User.email) == email.strip().lower())
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


@router.get("/me", response_model=AuthIdentityResponse)
async def get_current_user_identity(
    current_user: FirebaseUser = Depends(get_current_firebase_user),
) -> AuthIdentityResponse:
    return AuthIdentityResponse(
        authenticated=True,
        firebase_uid=current_user.uid,
        email=current_user.email,
        email_verified=current_user.email_verified,
    )


@router.post("/register/send-otp", response_model=OtpSentResponse)
async def send_registration_otp(
    payload: RegisterSendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> OtpSentResponse:
    """Send a 6-digit email verification OTP before creating a new account."""
    await enforce_rate_limit(request, scope="otp_send")
    _require_email_configured()

    email = payload.email

    # Check both PostgreSQL and Firebase Auth to prevent duplicate accounts.
    db_user = await _find_db_user_by_email(db, email)
    if db_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    try:
        fb_user = get_firebase_user_by_email(email)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if fb_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    otp_code, expires_in, cooldown = await otp_auth_store.issue_otp("register", email)
    recipient_name = " ".join(
        part.strip() for part in (payload.first_name or "", payload.last_name or "") if part.strip()
    ) or None

    try:
        await send_otp_email(
            to_email=email,
            otp_code=otp_code,
            purpose="register",
            recipient_name=recipient_name,
        )
    except EmailServiceError as exc:
        await otp_auth_store.rollback_otp("register", email)
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return OtpSentResponse(
        message=f"Verification code sent to {email}.",
        email=email,
        expires_in_seconds=expires_in,
        resend_cooldown_seconds=cooldown,
    )


@router.post("/register/verify", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def verify_registration_otp(
    payload: RegisterVerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Verify the registration OTP, create the Firebase user, and sync to PostgreSQL."""
    await enforce_rate_limit(request, scope="otp_verify")

    role_lower = payload.role.strip().lower()
    if role_lower == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative accounts cannot be registered publicly. Admin access must be provisioned by a platform administrator.",
        )
    if role_lower not in ("patient", "dentist"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid registration role '{payload.role}'. Allowed roles are 'patient' and 'dentist'.",
        )

    email = payload.email
    await otp_auth_store.verify_otp("register", email, payload.otp)

    # Re-check uniqueness after consuming OTP in case a concurrent registration finished first.
    if await _find_db_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    display_name = f"{payload.first_name} {payload.last_name}".strip()
    try:
        fb_record = create_firebase_user(
            email=email,
            password=payload.password,
            display_name=display_name,
            email_verified=True,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except firebase_auth.EmailAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )
    except Exception as exc:
        logger.error("Failed to create Firebase user during OTP registration: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not create account with the provided credentials.",
        )

    try:
        user = await UserService.sync_firebase_user(
            db=db,
            firebase_user=FirebaseUser(
                uid=fb_record.uid,
                email=email,
                email_verified=True,
                name=display_name,
            ),
            requested_role=role_lower,
            first_name=payload.first_name,
            last_name=payload.last_name,
        )
        return user
    except Exception as exc:
        logger.error("PostgreSQL sync failed after Firebase user creation; rolling back %s: %s", fb_record.uid, exc)
        try:
            delete_firebase_user(fb_record.uid)
        except Exception as cleanup_exc:
            logger.error("Failed to roll back Firebase user %s: %s", fb_record.uid, cleanup_exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to finalize account setup. Please try again.",
        )


@router.post("/password-reset/send-otp", response_model=OtpSentResponse)
async def send_password_reset_otp(
    payload: PasswordResetSendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> OtpSentResponse:
    """Send a 6-digit OTP to reset an existing account password."""
    await enforce_rate_limit(request, scope="otp_send")
    _require_email_configured()

    settings = get_settings()
    email = payload.email
    generic_message = "If an account exists for that email, a 6-digit verification code has been sent."

    try:
        fb_user = get_firebase_user_by_email(email)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    if fb_user is None:
        return OtpSentResponse(
            message=generic_message,
            email=email,
            expires_in_seconds=max(60, settings.otp_expiry_seconds),
            resend_cooldown_seconds=max(5, settings.otp_resend_cooldown_seconds),
        )

    db_user = await _find_db_user_by_email(db, email)
    recipient_name = (
        f"{db_user.first_name} {db_user.last_name}".strip()
        if db_user is not None
        else (fb_user.display_name or None)
    )

    otp_code, expires_in, cooldown = await otp_auth_store.issue_otp(
        "password_reset",
        email,
        metadata={"uid": fb_user.uid},
    )

    try:
        await send_otp_email(
            to_email=email,
            otp_code=otp_code,
            purpose="password_reset",
            recipient_name=recipient_name,
        )
    except EmailServiceError as exc:
        await otp_auth_store.rollback_otp("password_reset", email)
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return OtpSentResponse(
        message=generic_message,
        email=email,
        expires_in_seconds=expires_in,
        resend_cooldown_seconds=cooldown,
    )


@router.post("/password-reset/verify-otp", response_model=PasswordResetVerifyResponse)
async def verify_password_reset_otp(
    payload: PasswordResetVerifyOtpRequest,
    request: Request,
) -> PasswordResetVerifyResponse:
    """Verify a password reset OTP and issue a short-lived single-use reset token."""
    await enforce_rate_limit(request, scope="otp_verify")

    metadata = await otp_auth_store.verify_otp("password_reset", payload.email, payload.otp)
    uid = metadata.get("uid")
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset session is invalid. Please request a new code.",
        )

    reset_token, expires_in = await otp_auth_store.issue_reset_token(payload.email, str(uid))
    return PasswordResetVerifyResponse(
        verified=True,
        reset_token=reset_token,
        expires_in_seconds=expires_in,
    )


@router.post("/password-reset/confirm", response_model=AuthMessageResponse)
async def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
) -> AuthMessageResponse:
    """Set a new password using a verified single-use password reset token."""
    await enforce_rate_limit(request, scope="otp_verify")

    uid = await otp_auth_store.consume_reset_token(payload.email, payload.reset_token)
    try:
        update_firebase_user_password(uid, payload.new_password)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except firebase_auth.UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account could not be found.",
        )
    except Exception as exc:
        logger.error("Failed to update Firebase password for uid=%s: %s", uid, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to update password. Please choose a stronger password and try again.",
        )

    return AuthMessageResponse(
        message="Your password has been updated. You can now sign in with your new password."
    )
