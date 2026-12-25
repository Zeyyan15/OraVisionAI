"""
OraVisionAI — Oral Condition Knowledge Service

Serves the seven-class knowledge source in two views:
- patients: precautions only (app/knowledge/patient_precautions.json)
- approved dentists: the complete source text (app/knowledge/oral_disease_knowledge.json)

Retrieval is an exact lookup by classifier class. Both views return the stored text,
so medicine names and doses reach the dentist exactly as written in the source.
The optional AI summary lives in ai_summary_service.py.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.schemas.knowledge import (
    ClinicalConditionKnowledge,
    ClinicalKnowledgeResponse,
    KnowledgeGroup,
    KnowledgeSection,
    PatientPrecautionsResponse,
    TreatmentGroup,
    TreatmentRow,
)
from app.services.ai_inference_service import EFFICIENTNET_CLASS_MAPPING

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"

# "LABEL: optional text". A label whose words outside brackets are all capitals starts a section.
_LABEL = re.compile(r"^(?P<label>[^:]+):\s*(?P<text>.*)$")


@lru_cache
def _load(file_name: str) -> Dict[str, Any]:
    return json.loads((KNOWLEDGE_DIR / file_name).read_text(encoding="utf-8"))


def parse_document(lines: List[str]) -> Dict[str, Any]:
    """Splits one source document into its title, alerts and sections without dropping text."""
    title, *body = [line.strip() for line in lines if line.strip()]
    alerts: List[str] = []
    sections: List[KnowledgeSection] = []

    def current_section() -> KnowledgeSection:
        if not sections:
            sections.append(KnowledgeSection(title="Overview", groups=[]))
        return sections[-1]

    for line in body:
        if line.startswith("⚠"):
            alerts.append(line.lstrip("⚠️ ").strip())
            continue

        if line.startswith("- "):
            section = current_section()
            if not section.groups:
                section.groups.append(KnowledgeGroup(items=[]))
            section.groups[-1].items.append(line[2:].strip())
            continue

        match = _LABEL.match(line)
        if match:
            label, text = match["label"].strip(), match["text"].strip()
            outside_brackets = re.sub(r"\([^)]*\)", "", label)
            if outside_brackets == outside_brackets.upper():
                sections.append(KnowledgeSection(title=label, text=text or None, groups=[]))
                continue
            if not text:
                current_section().groups.append(KnowledgeGroup(title=label, items=[]))
                continue

        section = current_section()
        section.text = f"{section.text} {line}" if section.text else line

    return {"source_title": title, "alerts": alerts, "sections": sections}


class KnowledgeService:
    @staticmethod
    def resolve_class_code(value: str) -> str:
        """Accepts a class code ("MC") or a stored class name ("Mouth Cancer")."""
        wanted = value.strip().casefold()
        for code, name in EFFICIENTNET_CLASS_MAPPING.items():
            if wanted in (code.casefold(), name.casefold()):
                return code
        raise LookupError(f"No knowledge is available for condition '{value}'.")

    @classmethod
    def patient_precautions(cls, condition: str) -> PatientPrecautionsResponse:
        code = cls.resolve_class_code(condition)
        data = _load("patient_precautions.json")
        return PatientPrecautionsResponse(
            class_code=code,
            condition_name=EFFICIENTNET_CLASS_MAPPING[code],
            general=data["general"],
            **data["conditions"][code],
        )

    @staticmethod
    def source_text(code: str) -> Tuple[str, str]:
        """The condition name and its untouched source text, for a resolved class code."""
        lines = _load("oral_disease_knowledge.json")["documents"][code]
        return EFFICIENTNET_CLASS_MAPPING[code], "\n".join(lines)

    @staticmethod
    def clinical_knowledge() -> ClinicalKnowledgeResponse:
        data = _load("oral_disease_knowledge.json")
        tables = _load("treatment_tables.json")["conditions"]
        return ClinicalKnowledgeResponse(
            source=data["source"],
            review_status=data["review_status"],
            conditions=[
                ClinicalConditionKnowledge(
                    class_code=code,
                    condition_name=name,
                    treatments=[
                        TreatmentGroup(
                            goal=group["goal"],
                            rows=[TreatmentRow(medicine=m, dose=d, duration=t) for m, d, t in group["rows"]],
                        )
                        for group in tables[code]["groups"]
                    ],
                    treatment_sections=tables[code]["covers"],
                    **parse_document(data["documents"][code]),
                )
                for code, name in EFFICIENTNET_CLASS_MAPPING.items()
            ],
        )
