"""
OraVisionAI — Dentist Assessment Content Rules

A patient's review request creates a draft holding automatic filler text. That text
is not a clinical finding: it must never be shown as the dentist's notes or finalized.
"""

from __future__ import annotations

from typing import Optional

REQUEST_DEFAULT_NOTE = "Review requested by patient."
REQUEST_NOTE_PREFIX = "Patient notes:"
PENDING_TEXT = "Pending professional clinical evaluation."

INCOMPLETE_MESSAGE = (
    "Write your own clinical observations, diagnosis and treatment recommendation before finalizing."
)


class IncompleteAssessmentError(Exception):
    """Raised when someone tries to finalize an assessment without real clinical notes."""


def is_request_note(text: Optional[str]) -> bool:
    value = (text or "").strip()
    return value == REQUEST_DEFAULT_NOTE or value.startswith(REQUEST_NOTE_PREFIX)


def patient_message(text: Optional[str]) -> Optional[str]:
    """What the patient wrote with the review request, if anything."""
    value = (text or "").strip()
    if not value.startswith(REQUEST_NOTE_PREFIX):
        return None
    return value.removeprefix(REQUEST_NOTE_PREFIX).strip() or None


def clinical_text(text: Optional[str]) -> str:
    """The dentist's own words, or an empty string for blank and automatic filler text."""
    value = (text or "").strip()
    if value == PENDING_TEXT or is_request_note(value):
        return ""
    return value


def has_clinical_notes(assessment) -> bool:
    return all(
        clinical_text(getattr(assessment, field, None))
        for field in ("clinical_observations", "diagnosis_notes", "treatment_recommendation")
    )


def require_clinical_notes(assessment) -> None:
    if not has_clinical_notes(assessment):
        raise IncompleteAssessmentError(INCOMPLETE_MESSAGE)
