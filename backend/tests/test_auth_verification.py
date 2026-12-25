import unittest
from unittest.mock import patch

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from firebase_admin import auth

from app.core.auth import get_current_firebase_user
from app.core.firebase import verify_firebase_id_token


class AuthenticationVerificationTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()

        @app.get("/identity")
        async def identity(user=Depends(get_current_firebase_user)):
            return {"uid": user.uid}

        self.client = TestClient(app)

    def request_with_error(self, error):
        with patch("app.core.auth.verify_firebase_id_token", side_effect=error):
            return self.client.get("/identity", headers={"Authorization": "Bearer test-token"})

    def test_certificate_outage_is_service_unavailable(self):
        response = self.request_with_error(auth.CertificateFetchError("offline", cause=OSError()))
        self.assertEqual(response.status_code, 503)
        self.assertIn("cannot reach Firebase", response.json()["detail"])

    def test_expired_token_still_requires_refresh(self):
        response = self.request_with_error(auth.ExpiredIdTokenError("Token expired", cause=ValueError()))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_clock_error_has_actionable_message(self):
        response = self.request_with_error(auth.InvalidIdTokenError("Token used too early"))
        self.assertEqual(response.status_code, 503)
        self.assertIn("clock is out of sync", response.json()["detail"])

    def test_wrong_project_remains_unauthorized(self):
        response = self.request_with_error(auth.InvalidIdTokenError('incorrect "aud" claim'))
        self.assertEqual(response.status_code, 401)
        self.assertIn("same Firebase project", response.json()["detail"])

    def test_invalid_token_never_exposes_sdk_error(self):
        response = self.request_with_error(auth.InvalidIdTokenError("sensitive-token-detail"))
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("sensitive-token-detail", response.text)

    def test_valid_token_resolves_identity(self):
        with patch("app.core.auth.verify_firebase_id_token", return_value={"uid": "test-user"}):
            response = self.client.get("/identity", headers={"Authorization": "Bearer test-token"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"uid": "test-user"})

    def test_verification_keeps_sdk_checks_with_bounded_clock_tolerance(self):
        with patch("app.core.firebase.get_firebase_app", return_value="test-app"), \
             patch("app.core.firebase.auth.verify_id_token", return_value={"uid": "test-user"}) as verify:
            self.assertEqual(verify_firebase_id_token("test-token"), {"uid": "test-user"})
        verify.assert_called_once_with("test-token", app="test-app", check_revoked=False, clock_skew_seconds=30)


if __name__ == "__main__":
    unittest.main()
