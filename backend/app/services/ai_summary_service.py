"""
OraVisionAI — AI Clinical Summary (dentists only)

Retrieves the source text for one condition and asks a language model to organise it.
Only the condition name, the classifier score and the source text are sent: no patient
details or images. Figures in the answer that are absent from the source are reported.
"""

from __future__ import annotations

import re
import unicodedata
from typing import List, Optional, Set

from app.schemas.knowledge import AISummaryResponse
from app.services import llm_service
from app.services.knowledge_service import KnowledgeService

SYSTEM_PROMPT = """You are a clinical reference assistant writing for a licensed dentist.
Use only the reference text supplied by the user. Do not add medicines, doses, figures or advice that are not in it.
Copy every medicine name, strength, dose, frequency and duration exactly as written, without converting units.
If the reference does not cover something, say that it is not covered.
Format: Markdown with "##" headings, "-" bullet points and **bold** only. No tables, numbered lists or horizontal rules.
Use these headings in order: Condition overview, Recommended treatments, How to use them, Expected course, Precautions and escalation.
Keep every treatment, warning and follow-up item from the reference."""

_UNIT = r"(?:mcg|µg|μg|mg|kg|g|ml|l|%|gy|units?|billion)"
# "400mg", "400-600mg", "400 mg to 600 mg"
_DOSE = re.compile(
    rf"(\d+(?:\.\d+)?)\s*(?:{_UNIT})?(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?))?\s*({_UNIT})(?![a-z])"
)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[‐‑‒–—−]", "-", text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 100,000 -> 100000
    return re.sub(r"(?m)^\s*(?:#+\s*)?\d+[.)]\s+", "", text)  # list numbering


def _doses(text: str) -> Set[str]:
    found: Set[str] = set()
    for match in re.finditer(_DOSE, text):
        first, second, unit = match.groups()
        unit = unit.rstrip("s").replace("μ", "µ")
        # In "500mg-1g" each side carries its own unit, so read the first one separately.
        own = re.match(rf"{re.escape(first)}\s*({_UNIT})(?![a-z])", match.group(0))
        found.add(f"{first} {own.group(1).rstrip('s').replace('μ', 'µ') if own else unit}")
        if second:
            found.add(f"{second} {unit}")
    return found


def unverified_figures(answer: str, source: str) -> List[str]:
    """Numbers, and number-with-unit pairs, that appear in the answer but not in the source."""
    answer, source = _normalise(answer), _normalise(source)
    unknown_numbers = set(_NUMBER.findall(answer)) - set(_NUMBER.findall(source))
    unknown_doses = _doses(answer) - _doses(source)
    covered = {dose.split()[0] for dose in unknown_doses}
    return sorted(unknown_doses | (unknown_numbers - covered))


class AISummaryService:
    @staticmethod
    async def summarise(condition: str, confidence: Optional[float] = None) -> AISummaryResponse:
        code = KnowledgeService.resolve_class_code(condition)
        name, source = KnowledgeService.source_text(code)

        lines = [f"Condition: {name}"]
        if confidence is not None:
            lines.append(
                f"Image classifier score for this condition: {confidence * 100:.1f}% "
                "(a model score, not a diagnosis or a probability of disease)."
            )
        lines += ["", "Reference text:", source]
        result = await llm_service.generate(SYSTEM_PROMPT, "\n".join(lines))

        return AISummaryResponse(
            class_code=code,
            condition_name=name,
            summary=result.text,
            provider=result.provider,
            model=result.model,
            skipped_models=result.failures,
            unverified_figures=unverified_figures(result.text, "\n".join(lines)),
        )
