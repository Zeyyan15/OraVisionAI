"""
OraVisionAI — Transactional Email Service (Resend API)

Sends one-time verification codes (OTPs) for account registration and password reset
via Resend's HTTPS REST API.
"""

from __future__ import annotations

import base64
from functools import lru_cache
import html
import logging
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import httpx
from fastapi import status

from app.core.config import get_settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
LOGO_CID = "oravision-logo"
_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
OtpPurpose = Literal["register", "password_reset"]


@lru_cache(maxsize=1)
def _load_logo_base64() -> Optional[str]:
    """Load the OraVisionAI PNG logo as base64 for inline CID email embedding."""
    try:
        if _LOGO_PATH.is_file():
            return base64.b64encode(_LOGO_PATH.read_bytes()).decode("ascii")
    except OSError as exc:
        logger.warning("Could not load email logo asset from %s: %s", _LOGO_PATH, exc)
    return None


class EmailServiceError(Exception):
    """Raised when sending transactional email fails or is unconfigured."""

    def __init__(self, detail: str, status_code: int = status.HTTP_502_BAD_GATEWAY):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


_PURPOSE_COPY: Dict[OtpPurpose, Dict[str, str]] = {
    "register": {
        "subject": "Your OraVisionAI verification code",
        "heading": "Verify your email address",
        "intro": "Use the 6-digit verification code below to finish creating your OraVisionAI account.",
        "footer": "If you did not try to create an OraVisionAI account, you can safely ignore this email.",
    },
    "password_reset": {
        "subject": "Reset your OraVisionAI password",
        "heading": "Password reset verification code",
        "intro": "Use the 6-digit verification code below to verify your identity and set a new password.",
        "footer": "If you did not request a password reset, you can safely ignore this email. Your password has not changed.",
    },
}


def build_otp_email_content(
    otp_code: str,
    purpose: OtpPurpose,
    expires_minutes: int,
    recipient_name: Optional[str] = None,
    has_inline_logo: bool = True,
) -> Dict[str, str]:
    """Build subject, HTML, and plain-text bodies for an OTP email."""
    copy = _PURPOSE_COPY[purpose]
    greeting = (
        f"Hello {html.escape(recipient_name.strip())},"
        if recipient_name and recipient_name.strip()
        else "Hello,"
    )
    plain_greeting = (
        f"Hello {recipient_name.strip()},"
        if recipient_name and recipient_name.strip()
        else "Hello,"
    )
    safe_code = html.escape(otp_code)
    brand_markup = (
        f'<img src="cid:{LOGO_CID}" alt="OraVisionAI" width="170" '
        'style="display:block;width:170px;height:auto;border:0;outline:none;text-decoration:none;" />'
        if has_inline_logo
        else '<span style="font-size:18px;font-weight:700;color:#087f75;letter-spacing:-0.02em;">OraVisionAI</span>'
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:24px;background-color:#f4f8f7;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#173d3b;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#ffffff;border:1px solid #dce8e3;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="padding:20px 28px;background:#ffffff;border-bottom:1px solid #dce8e3;">
        {brand_markup}
      </td>
    </tr>
    <tr>
      <td style="padding:28px;">
        <h1 style="margin:0 0 12px;font-size:22px;font-weight:600;color:#173d3b;">{copy["heading"]}</h1>
        <p style="margin:0 0 12px;font-size:14px;line-height:1.6;color:#3d5a52;">{greeting}</p>
        <p style="margin:0 0 22px;font-size:14px;line-height:1.6;color:#3d5a52;">{copy["intro"]}</p>
        <div style="margin:0 0 22px;padding:16px 20px;background:#f4f8f7;border:1px solid #dce8e3;border-radius:10px;text-align:center;">
          <span style="display:inline-block;font-family:'Courier New',monospace;font-size:30px;font-weight:700;letter-spacing:8px;color:#087f75;">{safe_code}</span>
        </div>
        <p style="margin:0 0 10px;font-size:13px;line-height:1.5;color:#617471;">
          This code expires in <strong>{expires_minutes} minutes</strong>. Do not share it with anyone.
        </p>
        <p style="margin:0;font-size:12px;line-height:1.5;color:#849690;">{copy["footer"]}</p>
      </td>
    </tr>
  </table>
</body>
</html>"""

    text_body = (
        f"{copy['heading']}\n\n"
        f"{plain_greeting}\n\n"
        f"{copy['intro']}\n\n"
        f"Verification code: {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes. Do not share it with anyone.\n"
        f"{copy['footer']}\n"
    )
    return {
        "subject": copy["subject"],
        "html": html_body,
        "text": text_body,
    }


async def send_otp_email(
    to_email: str,
    otp_code: str,
    purpose: OtpPurpose,
    recipient_name: Optional[str] = None,
) -> None:
    """Send an OTP verification email through the Resend REST API."""
    settings = get_settings()
    api_key = settings.resend_api_key.get_secret_value().strip()
    from_email = settings.resend_from_email.strip()

    if not api_key:
        logger.warning("RESEND_API_KEY is not configured; cannot send %s OTP email.", purpose)
        raise EmailServiceError(
            "Email verification service is not configured on this server. Please set RESEND_API_KEY.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if not from_email:
        raise EmailServiceError(
            "Sender email address is not configured on this server. Please set RESEND_FROM_EMAIL.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    expires_minutes = max(1, settings.otp_expiry_seconds // 60)
    logo_b64 = _load_logo_base64()
    content = build_otp_email_content(
        otp_code=otp_code,
        purpose=purpose,
        expires_minutes=expires_minutes,
        recipient_name=recipient_name,
        has_inline_logo=bool(logo_b64),
    )

    payload: Dict[str, Any] = {
        "from": from_email,
        "to": [to_email],
        "subject": content["subject"],
        "html": content["html"],
        "text": content["text"],
    }
    if logo_b64:
        attachments: List[Dict[str, str]] = [
            {
                "content": logo_b64,
                "filename": "logo.png",
                "content_id": LOGO_CID,
            }
        ]
        payload["attachments"] = attachments
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(RESEND_API_URL, json=payload, headers=headers)
    except httpx.RequestError as exc:
        logger.error("Network error calling Resend API: %s", exc)
        raise EmailServiceError(
            "Could not reach the email delivery service. Please try again shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if response.status_code >= 400:
        detail_hint = ""
        try:
            body = response.json()
            if isinstance(body, dict) and body.get("message"):
                detail_hint = str(body["message"])
        except Exception:
            pass
        logger.error(
            "Resend API rejected email (%s) for purpose=%s: %s",
            response.status_code,
            purpose,
            detail_hint or response.text[:300],
        )
        # Surface actionable error for Resend sandbox/domain restrictions without leaking secrets.
        if response.status_code == 403 and "testing emails" in detail_hint.lower():
            raise EmailServiceError(
                "Resend test sender can only send to your verified Resend email. Verify a domain in Resend to email other addresses.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        raise EmailServiceError(
            "Failed to send verification email. Please verify your email address or try again shortly.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )
