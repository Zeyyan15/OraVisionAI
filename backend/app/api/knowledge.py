"""
OraVisionAI — Oral Condition Knowledge API

- GET /api/knowledge/precautions/{condition}: precautions only, for any signed-in user.
- GET /api/knowledge/clinical: the complete clinical text, for approved dentists only.
- POST /api/knowledge/clinical/{condition}/summary: AI summary, for approved dentists only.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_active_user, require_dentist
from app.core.security import enforce_rate_limit
from app.db.session import get_db
from app.models.dentist import Dentist
from app.models.user import User
from app.schemas.knowledge import (
    AISummaryRequest,
    AISummaryResponse,
    ClinicalKnowledgeResponse,
    PatientPrecautionsResponse,
)
from app.services.ai_summary_service import AISummaryService
from app.services.knowledge_service import KnowledgeService
from app.services.llm_service import LLMUnavailableError

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


async def require_approved_dentist(
    current_user: User = Depends(require_dentist),
    db: AsyncSession = Depends(get_db),
) -> User:
    """A dentist account alone is not enough: its credentials must be approved."""
    stmt = select(Dentist.verification_status).where(Dentist.user_id == current_user.id)
    if (await db.execute(stmt)).scalar_one_or_none() != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Clinical reference is available after your dentist account is approved.",
        )
    return current_user


@router.get(
    "/precautions/{condition}",
    response_model=PatientPrecautionsResponse,
    summary="Precautions for one screening condition",
)
async def get_precautions(
    condition: str,
    current_user: User = Depends(get_current_active_user),
) -> PatientPrecautionsResponse:
    try:
        return KnowledgeService.patient_precautions(condition)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get(
    "/clinical",
    response_model=ClinicalKnowledgeResponse,
    summary="Complete clinical knowledge for all seven conditions",
)
async def get_clinical_knowledge(
    current_user: User = Depends(require_approved_dentist),
) -> ClinicalKnowledgeResponse:
    return KnowledgeService.clinical_knowledge()


@router.post(
    "/clinical/{condition}/summary",
    response_model=AISummaryResponse,
    summary="AI-written summary of the clinical text for one condition",
)
async def create_ai_summary(
    condition: str,
    request: Request,
    body: AISummaryRequest,
    current_user: User = Depends(require_approved_dentist),
) -> AISummaryResponse:
    await enforce_rate_limit(request, scope="ai_summary", user_id=current_user.id)
    try:
        return await AISummaryService.summarise(condition, body.confidence)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
