import datetime
import io
import unittest
import uuid
from decimal import Decimal
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from PIL import Image

from app.services import pdf_report_renderer as renderer
from app.services.pdf_report_renderer import PDFReportRenderer
from app.services.report_service import ReportService
from app.services.storage_service import StorageService

UTC = datetime.timezone.utc
WHEN = datetime.datetime(2026, 11, 30, 9, 30, tzinfo=UTC)
NAMES = ["Canker Sore", "Cold Sore", "Gum Disease", "Mouth Cancer", "Oral Cancer", "Oral Lichen Planus", "Oral Thrush"]


def photo(orientation=None):
    buffer = io.BytesIO()
    image = Image.new("RGB", (640, 480), (190, 90, 100))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def user(first, last, role="patient"):
    return NS(id=uuid.uuid4(), first_name=first, last_name=last, role=role, email=f"{first}@example.invalid", phone_number="0300 0000000")


def assessment(finalized, text="Finalized observation text"):
    dentist = NS(user=user("Dana", "Dentist", "dentist"), specialization="Oral Medicine", license_number="LIC-1",
                 clinic_name="Demo Clinic", clinic_address="1 Demo Road")
    return NS(id=uuid.uuid4(), clinical_observations=text, diagnosis_notes="Diagnosis text",
              treatment_recommendation="Recommendation text", referral_needed=True, referral_specialty="Oral surgery",
              is_finalized=finalized, finalized_at=WHEN if finalized else None, dentist=dentist)


def make_screening(predicted="Oral Thrush", assessments=(), notes="White patches for a week.", complete=True):
    image = NS(id=uuid.uuid4(), storage_path="screenings/private/photo.jpg", file_name="photo.jpg", file_size_bytes=20480,
               image_width=640, image_height=480, image_sha256="a" * 64, is_primary=True, created_at=WHEN)
    model = NS(name="Classifier", version="v1.0", architecture="EfficientNetB0", input_shape="224x224x3")
    prediction = NS(id=uuid.uuid4(), screening_image_id=image.id, predicted_class=predicted, confidence=Decimal("0.91"),
                    inference_duration_ms=120, ai_model=model, xai_results=[],
                    probabilities=[NS(class_index=i, class_name=n, probability=Decimal("0.91" if n == predicted else "0.015"))
                                   for i, n in enumerate(NAMES)])
    prediction.xai_results = [NS(id=uuid.uuid4(), screening_image_id=image.id, method="grad_cam", target_layer="block6a",
                                 is_primary_user_facing=True, heatmap_storage_path="xai/private/heat.png",
                                 overlay_image_storage_path="xai/private/overlay.png")]
    profile = NS(medical_history=["Asthma"], dental_history=[], allergies=["Latex"], current_medications=["Salbutamol"],
                 smoking_status="never", alcohol_consumption="none", betel_quid_user=False, additional_notes="Extra note")
    patient = NS(id=uuid.uuid4(), user=user("Pat", "Example"), date_of_birth=datetime.date(1990, 12, 1),
                 gender="prefer_not_to_say", address="2 Demo Street", emergency_contact_name="Contact Person",
                 emergency_contact_phone="0300 1111111", medical_profile=profile if complete else None)
    risk = NS(ai_prediction_id=prediction.id, risk_level="moderate", risk_score=Decimal("50"),
              summary="Moderate priority.", recommended_action="Book a dental check.",
              contributing_factors=[{"category": "AI Classification", "observation": "Observed.", "source": "ai_predictions"}])
    detection = NS(id=uuid.uuid4(), screening_image_id=image.id, detected_class="item", confidence=Decimal("0.7"),
                   bbox_x_min=Decimal("0.2"), bbox_y_min=Decimal("0.2"), bbox_x_max=Decimal("0.6"), bbox_y_max=Decimal("0.7"),
                   ai_model=NS(name="Detector", version="v1.0"))
    appointment = NS(scheduled_start=WHEN, scheduled_end=WHEN, appointment_type="video_consultation", status="confirmed",
                     dentist=assessments[0].dentist if assessments else None, dentist_notes="PRIVATE APPOINTMENT NOTE")
    return NS(id=uuid.uuid4(), patient_id=patient.id, patient=patient, status="completed", created_at=WHEN,
              clinical_notes=notes, images=[image] if complete else [], ai_predictions=[prediction] if complete else [],
              yolo_detections=[detection] if complete else [], risk_assessment=risk if complete else None,
              dentist_assessments=list(assessments), appointments=[appointment] if complete else [], report=None)


def snapshot_of(screening, **kwargs):
    return ReportService.build_report_snapshot(screening, patient=screening.patient, report_number="RPT-TEST", **kwargs)


def render(snapshot, images=None):
    """Returns the PDF and every piece of text that was drawn into it."""
    drawn = []
    original = renderer._clean

    def spy(value):
        drawn.append(str(value))
        return original(value)

    with patch.object(renderer, "_clean", spy):
        pdf = PDFReportRenderer.render_pdf(snapshot, images)
    return pdf, "\n".join(drawn)


class ReportContentTests(unittest.TestCase):
    def test_every_presentable_detail_is_included(self):
        screening = make_screening(assessments=[assessment(True)])
        snapshot = snapshot_of(screening)
        files = {"screenings/private/photo.jpg": photo(6), "xai/private/overlay.png": photo()}
        pdf, text = render(snapshot, files)
        self.assertTrue(pdf.startswith(b"%PDF"))
        for expected in (
            "Pat Example", "01 Dec 1990", "35 years", "Prefer not to say", "2 Demo Street", "Contact Person",
            "Asthma", "Latex", "Salbutamol", "Extra note", "White patches for a week.", "Oral Thrush", "91.0%",
            "EfficientNetB0", "1 · Detector v1.0", "Book a dental check.", "Grad-CAM", "Dana Dentist", "LIC-1",
            "Finalized observation text", "Recommendation text", "Required: Oral surgery", "Video consultation",
            "Cut down on sugar.", "Canker Sore", "a" * 64,
        ):
            self.assertIn(expected, text)
        self.assertEqual(snapshot["review_status"], "reviewed")

    def test_restricted_content_never_appears(self):
        screening = make_screening(assessments=[assessment(False, text="UNFINISHED DRAFT WORDS")])
        snapshot = snapshot_of(screening)
        _, text = render(snapshot)
        for hidden in ("UNFINISHED DRAFT WORDS", "PRIVATE APPOINTMENT NOTE", "private/", "Fluconazole", "Nystatin"):
            self.assertNotIn(hidden, text)
        self.assertNotIn("UNFINISHED DRAFT WORDS", str(snapshot))
        self.assertEqual(snapshot["review_status"], "in_progress")
        self.assertIn("no completed clinical notes", text)

    def test_cancer_findings_are_marked_urgent(self):
        for name in ("Mouth Cancer", "Oral Cancer"):
            _, text = render(snapshot_of(make_screening(predicted=name)))
            self.assertIn(f"Urgent: {name} flagged by screening", text)
        _, text = render(snapshot_of(make_screening()))
        self.assertNotIn("Urgent:", text)

    def test_user_text_is_never_read_as_markup(self):
        hostile = '<img src="C:/Windows/win.ini" width="10" height="10"/> a < b & c <unclosed'
        screening = make_screening(notes=hostile, assessments=[assessment(True, text=hostile)])
        screening.patient.address = hostile
        screening.patient.user.first_name = "<b>"
        pdf, text = render(snapshot_of(screening))
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(hostile, text)

    def test_very_long_and_unsupported_text_still_renders(self):
        long_text = "A long clinical sentence. " * 1500
        screening = make_screening(notes=long_text + "\u062f\u0631\u062f", assessments=[assessment(True, text=long_text)])
        screening.patient.address = long_text[:4000]
        screening.patient.medical_profile.medical_history = [long_text[:3000]]
        pdf, _ = render(snapshot_of(screening))
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_empty_screening_and_missing_images_render(self):
        for screening in (make_screening(complete=False), make_screening()):
            pdf, text = render(snapshot_of(screening), {"screenings/private/photo.jpg": b"not an image"})
            self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertTrue(PDFReportRenderer.render_pdf({}).startswith(b"%PDF"))

    def test_fingerprint_follows_clinical_content_only(self):
        screening = make_screening()
        base = snapshot_of(screening)["clinical_fingerprint"]
        screening.ai_predictions[0].probabilities.reverse()
        screening.patient.address = "Moved later"
        self.assertEqual(snapshot_of(screening, revision=9)["clinical_fingerprint"], base)
        screening.dentist_assessments = [assessment(True)]
        self.assertNotEqual(snapshot_of(screening)["clinical_fingerprint"], base)


class ScoreFormattingTests(unittest.TestCase):
    def test_scores_are_never_overstated(self):
        self.assertEqual([renderer._percent(v) for v in (0.9997, 1, 0.999, 0.5056, 0.0004, 0)],
                         [">99.9%", ">99.9%", "99.9%", "50.6%", "<0.1%", "<0.1%"])


class _Result:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class ReportRefreshTests(unittest.IsolatedAsyncioTestCase):
    async def test_report_is_reused_until_the_dentist_finalizes(self):
        screening = make_screening()
        admin = user("Ada", "Admin", "admin")
        db = NS(execute=AsyncMock(return_value=_Result(screening)), add=lambda item: None,
                commit=AsyncMock(), refresh=AsyncMock())

        with patch.object(StorageService, "upload_report_pdf", return_value="reports/x.pdf") as upload, \
             patch.object(StorageService, "download_screening_image", return_value=photo()):
            first = await ReportService.generate_screening_report(db, admin, screening.id)
            screening.report = first
            self.assertIs(await ReportService.generate_screening_report(db, admin, screening.id), first)
            self.assertEqual(upload.call_count, 1)
            number = first.report_number
            self.assertIn("review pending", first.summary)

            screening.dentist_assessments = [assessment(True)]
            second = await ReportService.generate_screening_report(db, admin, screening.id)

        self.assertEqual(upload.call_count, 2)
        self.assertEqual(second.report_number, number)
        self.assertEqual(second.report_data["revision"], 2)
        self.assertEqual(second.report_data["review_status"], "reviewed")
        self.assertIn("Reviewed by a dentist", second.summary)

    async def test_download_refreshes_before_serving(self):
        report = NS(id=uuid.uuid4(), screening_id=uuid.uuid4(), report_number="RPT-TEST", pdf_storage_path="reports/x.pdf")
        db = NS(add=lambda item: None, commit=AsyncMock())
        admin = user("Ada", "Admin", "admin")
        with patch.object(ReportService, "get_report_by_id", AsyncMock(return_value=report)), \
             patch.object(ReportService, "generate_screening_report", AsyncMock(return_value=report)) as refresh, \
             patch.object(StorageService, "download_report_pdf", return_value=b"%PDF"):
            self.assertEqual(await ReportService.get_report_pdf_bytes(db, admin, report.id), (b"%PDF", "RPT-TEST.pdf"))
        refresh.assert_awaited_once_with(db, admin, report.screening_id)


if __name__ == "__main__":
    unittest.main()
