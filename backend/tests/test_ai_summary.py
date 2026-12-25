import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from pydantic import SecretStr

from app.api.knowledge import require_approved_dentist
from app.core.auth import get_current_active_user
from app.core.config import Settings
from app.core.security import rate_limiter
from app.main import app
from app.services import llm_service
from app.services.ai_summary_service import AISummaryService, unverified_figures
from app.services.knowledge_service import KnowledgeService
from app.services.llm_service import LLMResult, LLMUnavailableError

GROQ_KEY = "test-groq-key"
MISTRAL_KEY = "test-mistral-key"


def settings(groq=GROQ_KEY, mistral=MISTRAL_KEY, **extra):
    """Isolated settings, so a real backend/.env never affects these tests."""
    return Settings(_env_file=None, groq_api_key=SecretStr(groq), mistral_api_key=SecretStr(mistral), **extra)


def answer(text="ok", finish="stop"):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}, "finish_reason": finish}]})


class FallbackTests(unittest.IsolatedAsyncioTestCase):
    async def run_chain(self, replies, **keys):
        """replies: one response or exception for each request, in order."""
        sent = []

        def handler(request):
            sent.append((request.url.host, json.loads(request.content), request.headers["Authorization"]))
            reply = replies[len(sent) - 1]
            if isinstance(reply, Exception):
                raise reply
            return reply

        with patch.object(llm_service, "get_settings", return_value=settings(**keys)):
            result = await llm_service.generate("system", "user", transport=httpx.MockTransport(handler))
        return result, sent

    async def test_groq_answers_first(self):
        result, sent = await self.run_chain([answer("from groq")])
        self.assertEqual((result.provider, result.model, result.text), ("Groq", "openai/gpt-oss-120b", "from groq"))
        self.assertEqual(len(sent), 1)
        host, body, auth = sent[0]
        self.assertEqual((host, auth), ("api.groq.com", f"Bearer {GROQ_KEY}"))
        self.assertEqual(body["reasoning_effort"], "low")

    async def test_every_kind_of_failure_moves_to_mistral(self):
        failures = [
            httpx.Response(429), httpx.Response(401), httpx.Response(404), httpx.Response(500),
            httpx.ConnectError("offline"), httpx.ReadTimeout("slow"),
            answer("half", finish="length"), answer("   "), httpx.Response(200, text="not json"),
            httpx.Response(200, json={"choices": []}),
        ]
        for failure in failures:
            result, sent = await self.run_chain([failure, answer("from mistral")])
            self.assertEqual((result.provider, result.text), ("Mistral", "from mistral"), repr(failure))
            host, body, auth = sent[1]
            self.assertEqual((host, auth), ("api.mistral.ai", f"Bearer {MISTRAL_KEY}"))
            self.assertNotIn("reasoning_effort", body)
            self.assertEqual(len(result.failures), 1)

    async def test_groq_backup_is_last(self):
        result, sent = await self.run_chain([httpx.Response(429), httpx.Response(402), answer("backup")])
        self.assertEqual((result.provider, result.model), ("Groq", "openai/gpt-oss-20b"))
        self.assertIn("no API credit", result.failures[1])

    async def test_provider_without_a_key_is_skipped(self):
        result, sent = await self.run_chain([answer()], groq="")
        self.assertEqual([host for host, *_ in sent], ["api.mistral.ai"])
        _, sent = await self.run_chain([httpx.Response(429), answer()], mistral="")
        self.assertEqual([host for host, *_ in sent], ["api.groq.com", "api.groq.com"])

    async def test_all_failing_reports_reasons_without_keys(self):
        with self.assertRaises(LLMUnavailableError) as caught:
            await self.run_chain([httpx.Response(429, text=GROQ_KEY)] * 3)
        message = str(caught.exception)
        self.assertIn("rate limit", message)
        self.assertNotIn(GROQ_KEY, message)
        self.assertNotIn(MISTRAL_KEY, message)

    async def test_no_keys_explains_where_to_add_them(self):
        with self.assertRaisesRegex(LLMUnavailableError, "backend/.env"):
            await self.run_chain([], groq="", mistral="")

    def test_keys_are_not_printed(self):
        with patch.object(llm_service, "get_settings", return_value=settings()):
            printed = repr(llm_service.configured_models()) + repr(settings())
        self.assertNotIn(GROQ_KEY, printed)
        self.assertNotIn(MISTRAL_KEY, printed)


class FigureCheckTests(unittest.TestCase):
    def test_source_text_passes_its_own_check(self):
        for code in ("CaS", "CoS", "Gum", "MC", "OC", "OLP", "OT"):
            _, source = KnowledgeService.source_text(code)
            self.assertEqual(unverified_figures(source, source), [], code)

    def test_reformatting_is_not_flagged(self):
        _, source = KnowledgeService.source_text("OT")
        text = (
            "## 1. Treatments\n- Fluconazole 200 mg loading, then 100 mg daily for 7‑14 days\n"
            "- Nystatin 100000 units/mL"
        )
        self.assertEqual(unverified_figures(text, source), [])
        _, gum = KnowledgeService.source_text("Gum")
        self.assertEqual(unverified_figures("Valacyclovir 500 mg to 1 g twice daily", gum), [])

    def test_changed_or_invented_doses_are_flagged(self):
        _, source = KnowledgeService.source_text("OT")
        self.assertEqual(unverified_figures("Fluconazole 450mg daily", source), ["450 mg"])
        self.assertIn("200 g", unverified_figures("Fluconazole 200 g daily", source))
        self.assertIn("90", unverified_figures("Review after 90 days", source))


class SummaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_condition_score_and_source_are_sent(self):
        seen = {}

        async def fake(system_prompt, user_prompt):
            seen.update(system=system_prompt, user=user_prompt)
            return LLMResult("Fluconazole 999mg", "Mistral", "mistral-small-latest", ["Groq x: busy"])

        with patch.object(llm_service, "generate", fake):
            result = await AISummaryService.summarise("Oral Thrush", 0.915)
        _, source = KnowledgeService.source_text("OT")
        self.assertEqual(
            seen["user"],
            "Condition: Oral Thrush\nImage classifier score for this condition: 91.5% "
            "(a model score, not a diagnosis or a probability of disease).\n\nReference text:\n" + source,
        )
        self.assertEqual(result.unverified_figures, ["999 mg"])
        self.assertEqual(result.skipped_models, ["Groq x: busy"])


class SummaryEndpointTests(unittest.IsolatedAsyncioTestCase):
    path = "/api/knowledge/clinical/OT/summary"

    def setUp(self):
        rate_limiter.clear()

    def tearDown(self):
        app.dependency_overrides.clear()
        rate_limiter.clear()

    async def post(self, path=None, body=None):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            return await client.post(path or self.path, json=body or {})

    def sign_in_dentist(self):
        user = SimpleNamespace(id=uuid.uuid4(), role="dentist", is_active=True)
        app.dependency_overrides[require_approved_dentist] = lambda: user

    async def test_patients_and_visitors_are_refused(self):
        self.assertEqual((await self.post()).status_code, 401)
        patient = SimpleNamespace(id=uuid.uuid4(), role="patient", is_active=True)
        app.dependency_overrides[get_current_active_user] = lambda: patient
        self.assertEqual((await self.post()).status_code, 403)

    async def test_missing_keys_give_a_clear_503(self):
        self.sign_in_dentist()
        with patch.object(llm_service, "get_settings", return_value=settings("", "")):
            response = await self.post()
        self.assertEqual(response.status_code, 503)
        self.assertIn("GROQ_API_KEY", response.json()["detail"])

    async def test_unknown_condition_and_bad_score_are_rejected(self):
        self.sign_in_dentist()
        self.assertEqual((await self.post("/api/knowledge/clinical/Healthy/summary")).status_code, 404)
        self.assertEqual((await self.post(body={"confidence": 7})).status_code, 422)

    async def test_requests_are_rate_limited(self):
        self.sign_in_dentist()

        async def fake(*args):
            return LLMResult("ok", "Groq", "openai/gpt-oss-120b", [])

        with patch.object(llm_service, "generate", fake):
            codes = [(await self.post()).status_code for _ in range(7)]
        self.assertEqual(codes, [200] * 6 + [429])


if __name__ == "__main__":
    unittest.main()
