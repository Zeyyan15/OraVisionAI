"""
OraVisionAI — Oral Condition Knowledge Schemas
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class PatientPrecautionsResponse(BaseModel):
    """Patient-facing view. Deliberately has no field that can carry treatment details."""

    class_code: str
    condition_name: str
    urgent: Optional[str] = None
    precautions: List[str]
    see_a_dentist: List[str]
    emergency: List[str]
    general: List[str]


class KnowledgeGroup(BaseModel):
    title: Optional[str] = None
    items: List[str]


class KnowledgeSection(BaseModel):
    title: str
    text: Optional[str] = None
    groups: List[KnowledgeGroup]


class TreatmentRow(BaseModel):
    medicine: str
    dose: str
    duration: Optional[str] = None


class TreatmentGroup(BaseModel):
    goal: str
    rows: List[TreatmentRow]


class ClinicalConditionKnowledge(BaseModel):
    class_code: str
    condition_name: str
    source_title: str
    alerts: List[str]
    sections: List[KnowledgeSection]
    treatments: List[TreatmentGroup] = []
    # Titles of the sections that the treatment table already presents.
    treatment_sections: List[str] = []


class AISummaryRequest(BaseModel):
    confidence: Optional[float] = Field(default=None, ge=0, le=1)


class AISummaryResponse(BaseModel):
    class_code: str
    condition_name: str
    summary: str
    provider: str
    model: str
    skipped_models: List[str]
    unverified_figures: List[str]


class ClinicalKnowledgeResponse(BaseModel):
    source: str
    review_status: str
    conditions: List[ClinicalConditionKnowledge]
