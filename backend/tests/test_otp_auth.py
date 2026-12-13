import types
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth import router as auth_router
from app.core.exceptions import setup_exception_handlers
from app.core.security import rate_limiter
from app.db.session import get_db
from app.services.email_service import EmailServiceError, send_otp_email
from app.services.otp_auth_service import otp_auth_store


class _FakeExecuteResult:
    def __init__(self, value=None):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class OtpAuthEndpointsTests(unittest.TestCase):
    def setUp(self):
        otp_auth_store.clear()
        rate_limiter.clear()

        app = FastAPI()
        setup_exception_handlers(app)
        app.include_router(auth_router, prefix="/api")

        self.db_mock = MagicMock()
        self.db_mock.execute = AsyncMock(return_value=_FakeExecuteResult(None))

        async def override_db():
            yield self.db_mock

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)

        self.settings_patch = patch("app.api.auth.get_settings")
        mock_get_settings = self.settings_patch.start()
        fake_secret = MagicMock()
        fake_secret.get_secret_value.return_value = "test_app_password"
        mock_get_settings.return_value = types.SimpleNamespace(
            smtp_username="sender@example.com",
            smtp_password=fake_secret,
            smtp_from_email="OraVisionAI <sender@example.com>",
            otp_expiry_seconds=600,
            otp_resend_cooldown_seconds=45,
            otp_max_attempts=5,
            password_reset_token_expiry_seconds=600,
        )

    def tearDown(self):
        self.settings_patch.stop()
        otp_auth_store.clear()
        rate_limiter.clear()

    def test_register_otp_flow_creates_firebase_and_db_user(self):
        captured = {}

        async def fake_send_otp(to_email, otp_code, purpose, recipient_name=None):
            captured["email"] = to_email
            captured["otp"] = otp_code
            captured["purpose"] = purpose
            captured["name"] = recipient_name

        fake_user_response = {
            "id": "11111111-1111-1111-1111-111111111111",
            "firebase_uid": "fb-uid-123",
            "email": "jane@example.com",
            "role": "patient",
            "first_name": "Jane",
            "last_name": "Doe",
            "phone_number": None,
            "avatar_url": None,
            "is_active": True,
            "is_email_verified": True,
            "created_at": "2026-12-12T10:00:00Z",
            "updated_at": "2026-12-12T10:00:00Z",
        }

        with (
            patch("app.api.auth.get_firebase_user_by_email", return_value=None),
            patch("app.api.auth.send_otp_email", side_effect=fake_send_otp),
        ):
            res = self.client.post(
                "/api/auth/register/send-otp",
                json={"email": "Jane@Example.com", "first_name": "Jane", "last_name": "Doe"},
            )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(captured["email"], "jane@example.com")
        self.assertEqual(captured["purpose"], "register")
        self.assertEqual(len(captured["otp"]), 6)

        # Wrong OTP fails with remaining attempts
        bad_res = self.client.post(
            "/api/auth/register/verify",
            json={
                "email": "jane@example.com",
                "otp": "000000" if captured["otp"] != "000000" else "999999",
                "password": "Password1!",
                "role": "patient",
                "first_name": "Jane",
                "last_name": "Doe",
            },
        )
        self.assertEqual(bad_res.status_code, 400)
        self.assertIn("4 attempts remaining", bad_res.json()["detail"])

        # Correct OTP creates Firebase user & syncs PostgreSQL user
        fb_record = types.SimpleNamespace(uid="fb-uid-123")
        with (
            patch("app.api.auth.create_firebase_user", return_value=fb_record) as create_fb,
            patch("app.api.auth.UserService.sync_firebase_user", new=AsyncMock(return_value=fake_user_response)) as sync_db,
        ):
            ok_res = self.client.post(
                "/api/auth/register/verify",
                json={
                    "email": "jane@example.com",
                    "otp": captured["otp"],
                    "password": "Password1!",
                    "role": "patient",
                    "first_name": "Jane",
                    "last_name": "Doe",
                },
            )

        self.assertEqual(ok_res.status_code, 201)
        self.assertEqual(ok_res.json()["email"], "jane@example.com")
        create_fb.assert_called_once_with(
            email="jane@example.com",
            password="Password1!",
            display_name="Jane Doe",
            email_verified=True,
        )
        sync_db.assert_awaited_once()

    def test_register_send_otp_rejects_existing_email(self):
        with patch("app.api.auth.get_firebase_user_by_email", return_value=types.SimpleNamespace(uid="existing")):
            res = self.client.post(
                "/api/auth/register/send-otp",
                json={"email": "taken@example.com"},
            )
        self.assertEqual(res.status_code, 409)

    def test_register_send_otp_rolls_back_cooldown_on_resend_failure(self):
        with (
            patch("app.api.auth.get_firebase_user_by_email", return_value=None),
            patch("app.api.auth.send_otp_email", side_effect=EmailServiceError("Delivery failed", status_code=502)),
        ):
            first = self.client.post("/api/auth/register/send-otp", json={"email": "retry@example.com"})
        self.assertEqual(first.status_code, 502)

        with (
            patch("app.api.auth.get_firebase_user_by_email", return_value=None),
            patch("app.api.auth.send_otp_email", new=AsyncMock(return_value=None)),
        ):
            second = self.client.post("/api/auth/register/send-otp", json={"email": "retry@example.com"})
        self.assertEqual(second.status_code, 200)

    def test_password_reset_otp_and_new_password_flow(self):
        captured = {}

        async def fake_send_otp(to_email, otp_code, purpose, recipient_name=None):
            captured["otp"] = otp_code
            captured["purpose"] = purpose

        fb_user = types.SimpleNamespace(uid="fb-reset-uid", display_name="Jane Doe")
        with (
            patch("app.api.auth.get_firebase_user_by_email", return_value=fb_user),
            patch("app.api.auth.send_otp_email", side_effect=fake_send_otp),
        ):
            send_res = self.client.post(
                "/api/auth/password-reset/send-otp",
                json={"email": "jane@example.com"},
            )
        self.assertEqual(send_res.status_code, 200)
        self.assertEqual(captured["purpose"], "password_reset")

        verify_res = self.client.post(
            "/api/auth/password-reset/verify-otp",
            json={"email": "jane@example.com", "otp": captured["otp"]},
        )
        self.assertEqual(verify_res.status_code, 200)
        reset_token = verify_res.json()["reset_token"]
        self.assertTrue(verify_res.json()["verified"])

        with patch("app.api.auth.update_firebase_user_password") as update_pw:
            confirm_res = self.client.post(
                "/api/auth/password-reset/confirm",
                json={
                    "email": "jane@example.com",
                    "reset_token": reset_token,
                    "new_password": "NewPassword1!",
                },
            )
        self.assertEqual(confirm_res.status_code, 200)
        update_pw.assert_called_once_with("fb-reset-uid", "NewPassword1!")

        # Reusing the same reset_token fails (single-use)
        reuse_res = self.client.post(
            "/api/auth/password-reset/confirm",
            json={
                "email": "jane@example.com",
                "reset_token": reset_token,
                "new_password": "AnotherPassword1!",
            },
        )
        self.assertEqual(reuse_res.status_code, 400)

    def test_send_otp_email_sends_over_smtp(self):
        import asyncio

        fake_secret = MagicMock()
        fake_secret.get_secret_value.return_value = "test_app_password"
        fake_settings = types.SimpleNamespace(
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="sender@example.com",
            smtp_password=fake_secret,
            smtp_from_email="OraVisionAI <sender@example.com>",
            smtp_use_tls=True,
            otp_expiry_seconds=600,
        )

        fake_smtp = MagicMock()
        fake_smtp_cm = MagicMock()
        fake_smtp_cm.__enter__.return_value = fake_smtp
        fake_smtp_cm.__exit__.return_value = False
        with (
            patch("app.services.email_service.get_settings", return_value=fake_settings),
            patch("app.services.email_service.smtplib.SMTP", return_value=fake_smtp_cm),
        ):
            asyncio.run(
                send_otp_email(
                    to_email="jane@example.com",
                    otp_code="482913",
                    purpose="register",
                    recipient_name="Jane <script>",
                )
            )

        fake_smtp.login.assert_called_once_with("sender@example.com", "test_app_password")
        message = fake_smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "jane@example.com")
        self.assertIn("482913", message.as_string())
        self.assertIn("oravision-logo", message.as_string())
        self.assertIn("&lt;script&gt;", message.as_string())


if __name__ == "__main__":
    unittest.main()
