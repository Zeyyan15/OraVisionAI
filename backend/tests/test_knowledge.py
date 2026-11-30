import json
import unittest
import uuid
from types import SimpleNamespace

import httpx

from app.core.auth import get_current_active_user
from app.db.session import get_db
from app.main import app
from app.services.ai_inference_service import EFFICIENTNET_CLASS_CODES, EFFICIENTNET_CLASS_MAPPING
from app.services.knowledge_service import KNOWLEDGE_DIR, KnowledgeService
from app.services.risk_assessment_service import RiskAssessmentService

# Medicine, supplement and dosing words that appear in the clinical source.
TREATMENT_WORDS = (
    "benzocaine", "lidocaine", "peroxide", "chlorhexidine", "triamcinolone", "fluocinonide",
    "dexamethasone", "ibuprofen", "acetaminophen", "vitamin", "zinc", "acyclovir", "penciclovir",
    "docosanol", "abreva", "valacyclovir", "famciclovir", "povidone", "magic mouthwash",
    "cisplatin", "cetuximab", "pembrolizumab", "nivolumab", "opioid", "radiation", "chemo",
    "surgery", "clobetasol", "betamethasone", "tacrolimus", "pimecrolimus", "cyclosporine",
    "prednisone", "benzydamine", "nystatin", "fluconazole", "clotrimazole", "miconazole",
    "itraconazole", "probiotic", "pilocarpine", "palifermin", "caphosol", " mg", "mg ", "ml",
)


def _words(text: str) -> list:
    return text.replace(":", " ").split()


class KnowledgeContentTests(unittest.TestCase):
    def test_every_class_has_both_views(self):
        clinical = KnowledgeService.clinical_knowledge()
        self.assertEqual([c.class_code for c in clinical.conditions], EFFICIENTNET_CLASS_CODES)
        for code, name in EFFICIENTNET_CLASS_MAPPING.items():
            for value in (code, name, name.upper()):
                self.assertEqual(KnowledgeService.patient_precautions(value).class_code, code)

    def test_clinical_view_keeps_every_word_of_the_source(self):
        source = json.loads((KNOWLEDGE_DIR / "oral_disease_knowledge.json").read_text(encoding="utf-8"))
        for condition in KnowledgeService.clinical_knowledge().conditions:
            shown = [condition.source_title, *condition.alerts]
            for section in condition.sections:
                shown += [section.title, section.text or ""]
                for group in section.groups:
                    shown += [group.title or "", *group.items]
            expected = [
                word
                for line in source["documents"][condition.class_code]
                for word in _words(line.strip().removeprefix("- ").lstrip("⚠️ "))
            ]
            actual = [word for part in shown for word in _words(part)]
            self.assertEqual(sorted(actual), sorted(expected), condition.class_code)

    def test_patient_view_names_no_medicine_or_dose(self):
        for code in EFFICIENTNET_CLASS_CODES:
            text = KnowledgeService.patient_precautions(code).model_dump_json().lower()
            self.assertEqual([word for word in TREATMENT_WORDS if word in text], [], code)

    def test_both_cancer_classes_are_urgent_and_critical(self):
        for code in ("MC", "OC"):
            self.assertTrue(KnowledgeService.patient_precautions(code).urgent)
            for value in (code, EFFICIENTNET_CLASS_MAPPING[code]):
                level, *_ = RiskAssessmentService.evaluate_clinical_context(
                    primary_prediction=SimpleNamespace(predicted_class=value, confidence=0.9),
                    yolo_detections=[], medical_profile=None, patient=None,
                )
                self.assertEqual(level, "critical", value)

    def test_mc_is_not_presented_as_a_benign_cyst(self):
        self.assertEqual(EFFICIENTNET_CLASS_MAPPING["MC"], "Mouth Cancer")


class _Result:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class KnowledgeAccessTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self):
        app.dependency_overrides.clear()

    async def _get(self, path, role=None, verification=None):
        app.dependency_overrides.clear()

        async def db():
            async def execute(*args):
                return _Result(verification)
            yield SimpleNamespace(execute=execute)

        app.dependency_overrides[get_db] = db
        if role:
            user = SimpleNamespace(id=uuid.uuid4(), role=role, is_active=True)
            app.dependency_overrides[get_current_active_user] = lambda: user
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            return await client.get(path)

    async def test_sign_in_is_required(self):
        for path in ("/api/knowledge/precautions/OT", "/api/knowledge/clinical"):
            self.assertEqual((await self._get(path)).status_code, 401, path)

    async def test_patient_gets_precautions_but_never_the_clinical_text(self):
        allowed = await self._get("/api/knowledge/precautions/Oral%20Thrush", "patient")
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.json()["class_code"], "OT")
        for role in ("patient", "admin"):
            response = await self._get("/api/knowledge/clinical", role)
            self.assertEqual(response.status_code, 403, role)

    async def test_only_approved_dentists_get_the_clinical_text(self):
        for verification in (None, "pending", "rejected"):
            response = await self._get("/api/knowledge/clinical", "dentist", verification)
            self.assertEqual(response.status_code, 403, verification)
        response = await self._get("/api/knowledge/clinical", "dentist", "approved")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["conditions"]), 7)
        self.assertIn("Fluconazole", response.text)

    async def test_unknown_condition_is_not_found(self):
        response = await self._get("/api/knowledge/precautions/Healthy", "patient")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
