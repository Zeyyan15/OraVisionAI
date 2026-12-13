"""Branch tests for the mandatory pretrained healthy/unhealthy gate."""

from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
import uuid

from PIL import Image

from app.schemas.ai import ClassificationResult, ProbabilityItem, ScreeningDecisionResult
from app.services.oral_lesion_screening_service import OralLesionScreeningModel
from app.services.ai_inference_service import AIInferenceService


class _Result:
    def __init__(self, screening):
        self.screening = screening

    def scalar_one_or_none(self):
        return self.screening


class _Db:
    def __init__(self, screening):
        self.screening = screening
        self.added = []

    async def execute(self, _statement):
        return _Result(self.screening)

    def add(self, item):
        self.added.append(item)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def rollback(self):
        return None


def _screening():
    image = SimpleNamespace(
        id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
        storage_path="screenings/image-1.jpg",
        screening_decision=None,
        screening_confidence=None,
        screening_probabilities=None,
    )
    return SimpleNamespace(
        id=uuid.UUID("00000000-0000-0000-0000-000000000002"),
        images=[image],
        ai_predictions=[],
        yolo_detections=[],
        patient=SimpleNamespace(user=None, user_id="user-1"),
        status="uploading",
    )


def _gate(decision: str, confidence: float) -> ScreeningDecisionResult:
    healthy = confidence if decision == "healthy" else round(1 - confidence, 4)
    unhealthy = round(1 - healthy, 4)
    return ScreeningDecisionResult(
        decision=decision,
        confidence=confidence,
        healthy_probability=healthy,
        unhealthy_probability=unhealthy,
        probabilities={
            "benign_lesion": unhealthy / 3,
            "cancer": unhealthy / 3,
            "healthy": healthy,
            "opmd": unhealthy / 3,
        },
    )


class PretrainedScreeningGateTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, gate_result):
        screening = _screening()
        db = _Db(screening)
        with patch("app.services.ai_inference_service.OralLesionScreeningModel.is_available", return_value=True), \
             patch("app.services.ai_inference_service.StorageService.download_screening_image", return_value=b"image"), \
             patch.object(AIInferenceService, "screen_image", return_value=gate_result), \
             patch.object(AIInferenceService, "get_or_create_ai_model_record", new=AsyncMock(return_value=SimpleNamespace(id="model-1"))) as records, \
             patch.object(AIInferenceService, "classify_image") as classify, \
             patch.object(AIInferenceService, "detect_lesions", return_value=[]) as detect:
            response = await AIInferenceService.run_screening_inference(db, "patient-1", screening.id)
        return response, screening, classify, detect, records

    async def test_healthy_stops_before_the_seven_class_classifier(self):
        response, screening, classify, detect, records = await self._run(_gate("healthy", 0.93))
        self.assertEqual(response.results[0].screening.decision, "healthy")
        self.assertIsNone(response.results[0].classification)
        self.assertEqual(screening.images[0].screening_decision, "healthy")
        classify.assert_not_called()
        detect.assert_not_called()
        records.assert_not_awaited()

    async def test_unhealthy_reaches_the_existing_seven_class_classifier(self):
        prediction = ClassificationResult(
            predicted_class="Canker Sore",
            predicted_code="CaS",
            confidence=0.88,
            probabilities=[ProbabilityItem(class_index=0, class_code="CaS", class_name="Canker Sore", probability=0.88)],
        )
        screening = _screening()
        db = _Db(screening)
        with patch("app.services.ai_inference_service.OralLesionScreeningModel.is_available", return_value=True), \
             patch("app.services.ai_inference_service.StorageService.download_screening_image", return_value=b"image"), \
             patch.object(AIInferenceService, "screen_image", return_value=_gate("unhealthy", 0.92)), \
             patch.object(AIInferenceService, "get_or_create_ai_model_record", new=AsyncMock(return_value=SimpleNamespace(id="model-1"))) as records, \
             patch.object(AIInferenceService, "classify_image", return_value=(prediction, 17)) as classify, \
             patch.object(AIInferenceService, "detect_lesions", return_value=[]):
            response = await AIInferenceService.run_screening_inference(db, "patient-1", screening.id)
        self.assertEqual(response.results[0].screening.decision, "unhealthy")
        self.assertEqual(response.results[0].classification.predicted_class, "Canker Sore")
        classify.assert_called_once_with(b"image")
        self.assertEqual(records.await_count, 2)

    async def test_uncertain_stops_before_the_seven_class_classifier(self):
        response, screening, classify, detect, records = await self._run(_gate("uncertain", 0.61))
        self.assertEqual(response.results[0].screening.decision, "uncertain")
        self.assertIsNone(response.results[0].classification)
        self.assertEqual(screening.images[0].screening_decision, "uncertain")
        classify.assert_not_called()
        detect.assert_not_called()
        records.assert_not_awaited()


class ScreeningDecisionThresholdTests(unittest.TestCase):
    def setUp(self):
        import io
        import torch

        image = Image.new("RGB", (8, 4), color=(20, 30, 40))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        self.image_bytes = buffer.getvalue()
        self.torch = torch
        self.original = (
            OralLesionScreeningModel._model,
            OralLesionScreeningModel._config,
            OralLesionScreeningModel._device,
            OralLesionScreeningModel._load_attempted,
        )
        OralLesionScreeningModel._config = {"img_size": 8}
        OralLesionScreeningModel._device = torch.device("cpu")
        OralLesionScreeningModel._load_attempted = True

    def tearDown(self):
        (
            OralLesionScreeningModel._model,
            OralLesionScreeningModel._config,
            OralLesionScreeningModel._device,
            OralLesionScreeningModel._load_attempted,
        ) = self.original

    def _predict_from_logits(self, logits):
        class FixedModel:
            def __call__(self, _batch):
                return torch.tensor([logits], dtype=torch.float32)

        torch = self.torch
        OralLesionScreeningModel._model = FixedModel()
        return OralLesionScreeningModel.predict(self.image_bytes)

    def test_threshold_produces_healthy_unhealthy_and_uncertain_outcomes(self):
        # Class order is benign_lesion, cancer, healthy, opmd.
        self.assertEqual(self._predict_from_logits([0, 0, 5, 0]).decision, "healthy")
        self.assertEqual(self._predict_from_logits([0, 5, 0, 0]).decision, "unhealthy")
        # p(healthy) = 0.60, below the default 0.85 decision threshold.
        self.assertEqual(self._predict_from_logits([0, 0, 1.5041, 0]).decision, "uncertain")

if __name__ == "__main__":
    unittest.main()
