import io
import unittest
import uuid
import zipfile
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.auth import get_current_active_user
from app.core.security import rate_limiter
from app.db.session import get_db
from app.main import app
from app.schemas.dentist import DentistUpdate, DentistVerificationCreate
from app.services.admin_service import AdminService
from app.services.credential_document import MAX_DOCUMENT_BYTES, document_response, validate_document
from app.services.dentist_service import DentistService
from app.services.storage_service import StorageService

PDF = b"%PDF-1.7\n%demo\n"
DOC = bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 64


def word(*extra):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as package:
        for name in ("[Content_Types].xml", "word/document.xml", *extra):
            package.writestr(name, "<x/>")
    return buffer.getvalue()


class DocumentValidationTests(unittest.TestCase):
    def test_pdf_and_word_are_accepted(self):
        for name, data in (("a.pdf", PDF), ("a.PDF", PDF), ("a.doc", DOC), ("a.docx", word())):
            self.assertEqual(validate_document(name, data)[0], name.rsplit(".", 1)[1].lower())

    def test_everything_else_is_refused(self):
        refused = [
            ("a.png", PDF), ("a.docm", word()), ("noextension", PDF), ("a.pdf", b""), ("a.pdf", b"<html>"),
            ("a.docx", PDF), ("a.docx", b"PK\x03\x04broken"), ("a.doc", PDF),
            ("a.docx", word("word/vbaProject.bin")), ("a.pdf", PDF + b"0" * MAX_DOCUMENT_BYTES),
        ]
        for name, data in refused:
            with self.assertRaises(ValueError, msg=name):
                validate_document(name, data)


class SchemaTests(unittest.TestCase):
    def test_only_web_links_can_be_typed_in(self):
        base = {"document_type": "Licence", "file_name": "a.pdf"}
        DentistVerificationCreate(**base, document_url="https://example.com/licence")
        for url in ("javascript:alert(1)", "storage:screenings/p/photo.jpg", "data:text/html,x", "file:///etc/passwd", "https://", " "):
            with self.assertRaises(ValidationError, msg=url):
                DentistVerificationCreate(**base, document_url=url)

    def test_licence_number_format(self):
        self.assertEqual(DentistUpdate(license_number="  12345-D ").license_number, "12345-D")
        for value in ("", "ab", "PENDING-ABCD1234", "<b>12</b>", "x" * 51):
            with self.assertRaises(ValidationError, msg=value):
                DentistUpdate(license_number=value)


class _Taken:
    def __init__(self, found):
        self.found = found

    def scalars(self):
        return NS(first=lambda: self.found)


class LicenceRuleTests(unittest.IsolatedAsyncioTestCase):
    async def update(self, status, taken=None):
        dentist = NS(id=uuid.uuid4(), license_number="PENDING-1", verification_status=status)
        db = NS(execute=AsyncMock(return_value=_Taken(taken)), commit=AsyncMock(), refresh=AsyncMock())
        await DentistService.update_dentist_profile(db, dentist, DentistUpdate(license_number="AB-123"))
        return dentist

    async def test_pending_dentist_can_set_a_free_number(self):
        self.assertEqual((await self.update("pending")).license_number, "AB-123")

    async def test_approved_or_duplicate_numbers_are_refused(self):
        with self.assertRaisesRegex(ValueError, "cannot be changed"):
            await self.update("approved")
        with self.assertRaisesRegex(ValueError, "already registered"):
            await self.update("pending", taken=uuid.uuid4())


class DownloadTests(unittest.TestCase):
    def test_only_the_dentists_own_folder_is_served(self):
        dentist_id = uuid.uuid4()
        for url in (
            "storage:screenings/patient/photo.jpg", f"storage:verification/{uuid.uuid4()}/a.pdf",
            f"storage:verification/{dentist_id}/../../reports/a.pdf", f"verification/{dentist_id}/a.pdf",
            "https://example.com/a.pdf",
        ):
            with patch.object(StorageService, "download_document") as download:
                with self.assertRaises(HTTPException) as caught:
                    document_response(NS(dentist_id=dentist_id, document_url=url, file_name="a.pdf"))
                self.assertEqual(caught.exception.status_code, 404, url)
                download.assert_not_called()

    def test_download_is_an_attachment_with_a_safe_name(self):
        dentist_id = uuid.uuid4()
        record = NS(dentist_id=dentist_id, document_url=f"storage:verification/{dentist_id}/x.pdf",
                    file_name='..\\..\\Lice"nce\r\né.pdf')
        with patch.object(StorageService, "download_document", return_value=PDF):
            response = document_response(record)
        header = response.headers["content-disposition"]
        self.assertTrue(header.startswith('attachment; filename="Licence_.pdf"'), header)
        self.assertEqual(response.media_type, "application/pdf")


class UploadEndpointTests(unittest.IsolatedAsyncioTestCase):
    path = "/api/dentists/me/verification/document"

    def setUp(self):
        rate_limiter.clear()
        self.dentist = NS(id=uuid.uuid4())

        async def db():
            yield NS()

        app.dependency_overrides[get_db] = db
        self.sign_in("dentist")

    def tearDown(self):
        app.dependency_overrides.clear()
        rate_limiter.clear()

    def sign_in(self, role):
        user = NS(id=uuid.uuid4(), role=role, is_active=True)
        app.dependency_overrides[get_current_active_user] = lambda: user

    async def send(self, method="POST", path=None, name="licence.pdf", data=PDF, **kwargs):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            if method == "POST":
                kwargs.update(data={"document_type": "Dental Council Registration"}, files={"file": (name, data)})
            return await client.request(method, path or self.path, **kwargs)

    def services(self, latest=None, submit=None, upload=None):
        record = NS(id=uuid.uuid4(), dentist_id=self.dentist.id, status="pending", document_type="t",
                    document_url="storage:x", file_name="licence.pdf", file_size_bytes=1,
                    submitted_at="2026-12-01T00:00:00Z", reviewed_at=None, review_notes=None)
        self.submit = submit or AsyncMock(return_value=record)
        patches = [
            patch.object(DentistService, "get_or_create_dentist", AsyncMock(return_value=self.dentist)),
            patch.object(DentistService, "get_latest_verification", AsyncMock(return_value=latest)),
            patch.object(DentistService, "submit_verification", self.submit),
            patch.object(StorageService, "upload_credential_document", **(upload or {"return_value": f"verification/{self.dentist.id}/f.pdf"})),
            patch.object(StorageService, "delete_storage_object"),
        ]
        mocks = [p.start() for p in patches]
        self.addCleanup(patch.stopall)
        return mocks[3], mocks[4]

    async def test_upload_is_stored_and_submitted(self):
        upload, delete = self.services()
        response = await self.send()
        self.assertEqual(response.status_code, 201, response.text)
        upload.assert_called_once_with(PDF, self.dentist.id, "pdf", "application/pdf")
        submitted = self.submit.await_args.kwargs["create_data"]
        self.assertEqual(submitted.document_url, f"storage:verification/{self.dentist.id}/f.pdf")
        self.assertEqual((submitted.file_name, submitted.file_size_bytes), ("licence.pdf", len(PDF)))
        delete.assert_not_called()

    async def test_bad_file_pending_request_and_wrong_role_store_nothing(self):
        upload, _ = self.services(latest=NS(status="pending"))
        self.assertEqual((await self.send(name="photo.png")).status_code, 400)
        self.assertEqual((await self.send()).status_code, 409)
        self.sign_in("patient")
        self.assertEqual((await self.send()).status_code, 403)
        upload.assert_not_called()

    async def test_storage_failure_is_reported(self):
        self.services(upload={"side_effect": RuntimeError("down")})
        self.assertEqual((await self.send()).status_code, 503)
        self.submit.assert_not_awaited()

    async def test_stored_file_is_removed_if_the_submission_fails(self):
        _, delete = self.services(submit=AsyncMock(side_effect=OSError("database down")))
        self.assertEqual((await self.send()).status_code, 500)
        delete.assert_called_once_with(f"verification/{self.dentist.id}/f.pdf")

    async def test_only_admins_can_download_another_dentists_document(self):
        path = f"/api/admin/dentist-verifications/{uuid.uuid4()}/document"
        for role in ("patient", "dentist"):
            self.sign_in(role)
            self.assertEqual((await self.send("GET", path)).status_code, 403, role)
        record = NS(dentist_id=self.dentist.id, file_name="licence.pdf",
                    document_url=f"storage:verification/{self.dentist.id}/f.pdf")
        self.sign_in("admin")
        with patch.object(AdminService, "get_dentist_verification_by_id", AsyncMock(return_value=record)), \
             patch.object(AdminService, "create_audit_log", AsyncMock()) as audit, \
             patch.object(StorageService, "download_document", return_value=PDF):
            response = await self.send("GET", path)
        self.assertEqual((response.status_code, response.content), (200, PDF))
        audit.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
