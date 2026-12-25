import datetime
import io
import unittest
import uuid
from types import SimpleNamespace as NS

import httpx
import numpy as np
from PIL import Image

from app.core.auth import get_current_active_user
from app.core.security import rate_limiter
from app.main import app
from app.services.ai_summary_service import unverified_figures
from app.services.assessment_content import (
    IncompleteAssessmentError,
    clinical_text,
    has_clinical_notes,
    require_clinical_notes,
)
from app.services.dentist_assessment_service import DentistAssessmentService
from app.services.knowledge_service import KnowledgeService

MEDICINES = (
    "benzocaine", "lidocaine", "peroxide", "chlorhexidine", "saltwater", "triamcinolone", "fluocinonide",
    "dexamethasone", "ibuprofen", "acetaminophen", "b12", "acyclovir", "penciclovir", "docosanol",
    "valacyclovir", "famciclovir", "petroleum", "povidone", "magic mouthwash", "cisplatin", "cetuximab",
    "pembrolizumab", "nivolumab", "opioid", "clobetasol", "betamethasone", "tacrolimus", "pimecrolimus",
    "cyclosporine", "prednisone", "benzydamine", "nystatin", "fluconazole", "folic", "probiotic",
    "clotrimazole", "miconazole", "itraconazole", "pilocarpine", "palifermin", "caphosol", "yogurt",
)


class TreatmentTableTests(unittest.TestCase):
    def each_condition(self):
        for condition in KnowledgeService.clinical_knowledge().conditions:
            table = "\n".join(
                f"{row.medicine}: {row.dose}. {row.duration or ''}"
                for group in condition.treatments for row in group.rows
            )
            covered = [s for s in condition.sections if s.title in condition.treatment_sections]
            covered_text = "\n".join(
                f"{s.title}\n{s.text or ''}\n" + "\n".join(f"{g.title or ''}\n" + "\n".join(g.items) for g in s.groups)
                for s in covered
            )
            yield condition, table, covered, covered_text

    def test_every_covered_section_exists(self):
        for condition, table, covered, _ in self.each_condition():
            self.assertTrue(table, condition.class_code)
            self.assertEqual([s.title for s in covered], condition.treatment_sections, condition.class_code)

    def test_no_figure_is_invented(self):
        for condition, table, *_ in self.each_condition():
            _, source = KnowledgeService.source_text(condition.class_code)
            self.assertEqual(unverified_figures(table, source), [], condition.class_code)

    def test_no_dose_or_medicine_is_lost(self):
        for condition, table, covered, covered_text in self.each_condition():
            # Section titles hold no doses, so compare only the lines under them.
            body = covered_text
            for section in covered:
                body = body.replace(section.title, "")
            self.assertEqual(unverified_figures(body, table), [], condition.class_code)
            missing = [m for m in MEDICINES if m in body.casefold() and m not in table.casefold()]
            self.assertEqual(missing, [], condition.class_code)

    def test_duration_is_given_only_where_the_source_states_one(self):
        gum = next(c for c in KnowledgeService.clinical_knowledge().conditions if c.class_code == "Gum")
        rows = {row.medicine: row for group in gum.treatments for row in group.rows}
        self.assertEqual(rows["Chlorhexidine gluconate 0.12%"].duration, "7-10 days")
        for name in ("Hydrogen peroxide 1.5%", "Ibuprofen", "Viscous lidocaine 2%", "Povidone-iodine mouthwash"):
            self.assertIsNone(rows[name].duration, name)
        self.assertNotIn("swallow", rows["Viscous lidocaine 2%"].dose.lower())


def record(observations, diagnosis, treatment, finalized=False):
    now = datetime.datetime.now(datetime.timezone.utc)
    return NS(id=uuid.uuid4(), screening_id=uuid.uuid4(), dentist_id=uuid.uuid4(), clinical_observations=observations,
              diagnosis_notes=diagnosis, treatment_recommendation=treatment, referral_needed=False, referral_specialty=None,
              is_finalized=finalized, finalized_at=now if finalized else None, created_at=now, updated_at=now, dentist=None)


PENDING = "Pending professional clinical evaluation."


class AssessmentContentTests(unittest.TestCase):
    def test_filler_text_is_never_a_clinical_note(self):
        for filler in ("Review requested by patient.", "Patient notes: it hurts", PENDING, "   ", None):
            self.assertEqual(clinical_text(filler), "", repr(filler))
        self.assertEqual(clinical_text("  White patch seen. "), "White patch seen.")

    def test_untouched_or_partial_assessments_cannot_be_finalized(self):
        for case in (
            record("Review requested by patient.", PENDING, PENDING),
            record("Seen.", PENDING, "Review in a week."),
            record("Seen.", "Candidiasis.", "  "),
        ):
            with self.assertRaises(IncompleteAssessmentError):
                require_clinical_notes(case)
        require_clinical_notes(record("Seen.", "Candidiasis.", "Review in a week."))

    def test_responses_show_filler_as_empty_and_keep_the_patients_message(self):
        response = DentistAssessmentService._build_assessment_response(
            record("Patient notes: sore for a week", PENDING, PENDING, finalized=True))
        self.assertEqual(
            (response.clinical_observations, response.diagnosis_notes, response.treatment_recommendation), ("", "", ""))
        self.assertEqual(response.patient_request_note, "sore for a week")
        silent = DentistAssessmentService._build_assessment_response(
            record("Review requested by patient.", PENDING, PENDING))
        self.assertEqual((silent.clinical_observations, silent.patient_request_note), ("", None))
        written = DentistAssessmentService._build_assessment_response(record("Seen.", "Dx.", "Plan."))
        self.assertEqual((written.clinical_observations, written.patient_request_note), ("Seen.", None))
        self.assertTrue(has_clinical_notes(record("a", "b", "c")))


class GradientExplanationTests(unittest.TestCase):
    """The real classifier nests its backbone; a small model of the same shape stands in."""

    @classmethod
    def setUpClass(cls):
        import tensorflow as tf

        tf.keras.utils.set_random_seed(3)
        inner = tf.keras.Input((224, 224, 3))
        x = tf.keras.layers.Conv2D(4, 3, strides=16, activation="relu", name="block6a_expand_conv")(inner)
        x = tf.keras.layers.Conv2D(6, 1, activation="relu", name="top_conv")(x)
        backbone = tf.keras.Model(inner, x, name="efficientnetb0")
        backbone.trainable = False
        outer = tf.keras.Input((224, 224, 3))
        y = tf.keras.Sequential([tf.keras.layers.RandomFlip()], name="augmentation")(outer)
        y = backbone(y)
        y = tf.keras.layers.GlobalAveragePooling2D()(y)
        y = tf.keras.layers.Dropout(0.5)(y)
        cls.model = tf.keras.Model(outer, tf.keras.layers.Dense(7, activation="softmax")(y))
        buffer = io.BytesIO()
        Image.fromarray(np.random.default_rng(1).integers(0, 255, (240, 320, 3), dtype=np.uint8)).save(buffer, "PNG")
        cls.image = buffer.getvalue()

    def test_replayed_pass_matches_the_model(self):
        from app.services.ai_inference_service import preprocess_image_for_efficientnet
        from app.services.xai_service import build_activation_forward

        batch = preprocess_image_for_efficientnet(self.image)
        forward, name = build_activation_forward(self.model, "block6a_expand_conv")
        activations, predictions = forward(batch)
        self.assertEqual((name, activations.shape[-1]), ("block6a_expand_conv", 4))
        np.testing.assert_allclose(np.asarray(predictions), self.model.predict(batch, verbose=0), atol=1e-5)

    def test_all_activation_methods_work_with_a_nested_backbone(self):
        from app.services.xai_service import XAIAlgorithms

        for method in ("grad_cam", "grad_cam_plus_plus", "layer_cam", "score_cam"):
            heatmap, layer = getattr(XAIAlgorithms, method)(self.model, self.image, 2, "block6a_expand_conv")
            self.assertEqual(layer, "block6a_expand_conv", method)
            self.assertEqual(heatmap.ndim, 2, method)
            self.assertTrue(np.isfinite(heatmap).all(), method)


class HeatmapAccessTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self):
        app.dependency_overrides.clear()
        rate_limiter.clear()

    async def test_only_dentists_may_ask_for_a_review_heatmap(self):
        path = f"/api/screenings/{uuid.uuid4()}/review/heatmap"
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            self.assertEqual((await client.post(path)).status_code, 401)
            for role in ("patient", "admin"):
                app.dependency_overrides[get_current_active_user] = lambda role=role: NS(id=uuid.uuid4(), role=role, is_active=True)
                self.assertEqual((await client.post(path)).status_code, 403, role)


if __name__ == "__main__":
    unittest.main()
