"""OraVisionAI transactional email service using authenticated SMTP."""

from __future__ import annotations

import asyncio
import base64
from email.message import EmailMessage
from functools import lru_cache
import html
import logging
from pathlib import Path
import smtplib
from typing import Any, Dict, List, Literal, Optional

from fastapi import status

from app.core.config import get_settings

logger = logging.getLogger(__name__)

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
    """Send an OTP verification email through authenticated SMTP."""
    settings = get_settings()
    username = settings.smtp_username.strip()
    password = settings.smtp_password.get_secret_value().strip()
    from_email = settings.smtp_from_email.strip() or username

    if not username or not password:
        logger.warning("SMTP credentials are not configured; cannot send %s OTP email.", purpose)
        raise EmailServiceError(
            "Email verification service is not configured on this server. Please set SMTP_USERNAME and SMTP_PASSWORD.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if not from_email:
        raise EmailServiceError(
            "Sender email address is not configured on this server. Please set SMTP_FROM_EMAIL or SMTP_USERNAME.",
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

    try:
        message = EmailMessage()
        message["From"] = from_email
        message["To"] = to_email
        message["Subject"] = content["subject"]
        message.set_content(content["text"])
        message.add_alternative(content["html"], subtype="html")
        if logo_b64:
            html_part = message.get_payload()[-1]
            html_part.add_related(
                base64.b64decode(logo_b64),
                maintype="image",
                subtype="png",
                cid=f"<{LOGO_CID}>",
            )

        await asyncio.to_thread(
            _send_smtp_message,
            settings.smtp_host,
            settings.smtp_port,
            username,
            password,
            message,
            settings.smtp_use_tls,
        )
    except (OSError, smtplib.SMTPException) as exc:
        logger.error("SMTP delivery failed for purpose=%s: %s", purpose, exc)
        raise EmailServiceError(
            "Could not reach the email delivery service. Please try again shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


def _send_smtp_message(
    host: str,
    port: int,
    username: str,
    password: str,
    message: EmailMessage,
    use_tls: bool,
) -> None:
    """Blocking SMTP send, executed in a worker thread by the async API."""
    with smtplib.SMTP(host, port, timeout=20) as server:
        server.ehlo()
        if use_tls:
            server.starttls()
            server.ehlo()
        server.login(username, password)
        server.send_message(message)
