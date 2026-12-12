"""
OraVisionAI — Firebase Admin SDK Integration

Initializes Firebase Admin SDK using service account credentials from settings.
Provides server-side token verification for Firebase Authentication.
Firebase Storage has been replaced by Supabase Storage (Phase 31).
Never logs credentials, private keys, or raw tokens.
"""

import logging
from typing import Any, Dict, Optional

import firebase_admin
from firebase_admin import auth, credentials

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_firebase_app: Optional[firebase_admin.App] = None


def initialize_firebase() -> Optional[firebase_admin.App]:
    global _firebase_app

    if _firebase_app is not None:
        return _firebase_app

    if firebase_admin._apps:
        _firebase_app = firebase_admin.get_app()
        return _firebase_app

    settings = get_settings()

    project_id = settings.firebase_project_id.strip() if settings.firebase_project_id else ""
    client_email = settings.firebase_client_email.strip() if settings.firebase_client_email else ""
    private_key = settings.firebase_private_key.strip() if settings.firebase_private_key else ""

    if not project_id or not client_email or not private_key:
        logger.warning(
            "Firebase credentials are not fully configured. "
            "Firebase authentication will be disabled until valid credentials are provided."
        )
        return None

    try:
        formatted_private_key = private_key.replace("\\n", "\n")
        cert_dict = {
            "type": "service_account",
            "project_id": project_id,
            "private_key": formatted_private_key,
            "client_email": client_email,
            "token_uri": "https://oauth2.googleapis.com/token",
        }

        cred = credentials.Certificate(cert_dict)
        app_options = {"projectId": project_id}

        _firebase_app = firebase_admin.initialize_app(
            cred,
            app_options,
        )
        logger.info("Firebase Admin SDK initialized successfully for project: %s", project_id)
        return _firebase_app
    except Exception as exc:
        logger.error("Failed to initialize Firebase Admin SDK: %s", exc)
        return None


def get_firebase_app() -> Optional[firebase_admin.App]:
    return initialize_firebase()


def verify_firebase_id_token(token: str) -> Dict[str, Any]:
    app = get_firebase_app()
    if app is None:
        raise RuntimeError("Firebase Admin SDK is not configured on this server.")

    # Allow a small difference between the server clock and Firebase's clock.
    # Signature, issuer, audience, and expiry verification still run in the SDK.
    decoded_token = auth.verify_id_token(
        token, app=app, check_revoked=False, clock_skew_seconds=30
    )
    return decoded_token


def _require_firebase_app() -> firebase_admin.App:
    app = get_firebase_app()
    if app is None:
        raise RuntimeError("Firebase Admin SDK is not configured on this server.")
    return app


def get_firebase_user_by_email(email: str) -> Optional[auth.UserRecord]:
    """Look up a Firebase Auth user by email, returning None if not found."""
    app = _require_firebase_app()
    try:
        return auth.get_user_by_email(email, app=app)
    except auth.UserNotFoundError:
        return None


def create_firebase_user(
    email: str,
    password: str,
    display_name: str,
    email_verified: bool = True,
) -> auth.UserRecord:
    """Create a Firebase Auth user server-side after OTP verification."""
    app = _require_firebase_app()
    return auth.create_user(
        email=email,
        password=password,
        display_name=display_name,
        email_verified=email_verified,
        app=app,
    )


def update_firebase_user_password(uid: str, new_password: str) -> auth.UserRecord:
    """Update a Firebase Auth user's password and revoke existing refresh tokens."""
    app = _require_firebase_app()
    record = auth.update_user(uid, password=new_password, app=app)
    auth.revoke_refresh_tokens(uid, app=app)
    return record


def delete_firebase_user(uid: str) -> None:
    """Delete a Firebase Auth user (used to roll back failed onboarding)."""
    app = _require_firebase_app()
    auth.delete_user(uid, app=app)
