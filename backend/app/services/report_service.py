"""
OraVisionAI — Clinical Report Domain Service

Orchestrates clinical report generation, historical diagnostic snapshot assembly,
unique report number assignment, ReportLab PDF rendering, cloud storage upload,
multi-role access authorization (Patient, Dentist, Admin), and immutable audit logging.
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.ai_prediction import AIPrediction
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.dentist import Dentist
from app.models.dentist_assessment import DentistAssessment
from app.models.patient import Patient
from app.models.patient_dentist_relationship import PatientDentistRelationship
from app.models.prediction_probability import PredictionProbability
from app.models.report import Report
from app.models.risk_assessment import RiskAssessment
from app.models.screening import Screening
from app.models.screening_image import ScreeningImage
from app.models.user import User
from app.models.xai_result import XAIResult
from app.models.yolo_detection import YOLODetection
from app.schemas.report import ReportResponse, ReportSummaryResponse
from app.services.ai_inference_service import EFFICIENTNET_CLASS_MAPPING
from app.services.assessment_content import has_clinical_notes
from app.services.knowledge_service import KnowledgeService
from app.services.pdf_report_renderer import PDFReportRenderer
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)


def generate_report_number() -> str:
    """
    Generates a unique, collision-resistant clinical report identifier.
    Format: RPT-YYYYMMDD-XXXXXX (e.g. RPT-20260901-A4F98B)
    """
    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    random_hex = uuid.uuid4().hex[:6].upper()
    return f"RPT-{today_str}-{random_hex}"


def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value else None


def _full_name(user: Optional[User]) -> str:
    if user is None:
        return ""
    return f"{user.first_name or ''} {user.last_name or ''}".strip()


def _age_on(birth: Optional[datetime.date], day: datetime.date) -> Optional[int]:
    if not birth:
        return None
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def _clinical_fingerprint(snapshot: Dict[str, Any]) -> str:
    """
    Changes when the layout or the clinical content of a screening changes. Later edits to
    the patient's profile do not count: the report records the screening as it stood.
    """
    keys = ("primary_prediction", "predictions", "detections", "xai_results",
            "risk_assessment", "review_status", "dentist_assessments", "precautions")
    content = {"layout": PDFReportRenderer.LAYOUT_VERSION, **{key: snapshot.get(key) for key in keys}}
    # Row order from the database is not guaranteed.
    for key, value in content.items():
        if isinstance(value, list):
            content[key] = sorted(value, key=lambda item: json.dumps(item, sort_keys=True, default=str))
    return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode("utf-8")).hexdigest()


class ReportService:
    """Consolidated clinical report domain service."""

    @staticmethod
    async def verify_user_report_access(
        db: AsyncSession,
        user: User,
        screening: Screening,
    ) -> bool:
        """
        Verifies whether the authenticated user has legitimate clinical authority to view the report.
        - Patient: Must own the screening (screening.patient_id == patient.id)
        - Dentist: Must have an active PatientDentistRelationship with the patient
        - Admin: Full oversight access
        """
        if user.role == "admin":
            return True

        if user.role == "patient":
            stmt = select(Patient).where(Patient.user_id == user.id)
            patient = (await db.execute(stmt)).scalar_one_or_none()
            if patient and patient.id == screening.patient_id:
                return True
            return False

        if user.role == "dentist":
            stmt_dentist = select(Dentist).where(Dentist.user_id == user.id)
            dentist = (await db.execute(stmt_dentist)).scalar_one_or_none()
            if not dentist:
                return False

            stmt_rel = select(PatientDentistRelationship).where(
                PatientDentistRelationship.patient_id == screening.patient_id,
                PatientDentistRelationship.dentist_id == dentist.id,
                PatientDentistRelationship.status == "active",
            )
            rel = (await db.execute(stmt_rel)).scalar_one_or_none()
            return rel is not None

        return False

    @staticmethod
    def build_report_snapshot(
        screening: Screening,
        patient: Optional[Patient] = None,
        report_title: str = "Oral Health AI Screening Report",
        report_number: Optional[str] = None,
        generated_by: Optional[User] = None,
        revision: int = 1,
    ) -> Dict[str, Any]:
        """
        Assembles a frozen record of everything the report may present. Excluded on purpose:
        unfinished dentist drafts, private appointment notes and the dentist-only knowledge.
        """
        images = sorted(screening.images or [], key=lambda i: (not i.is_primary, str(i.created_at)))

        def prediction_dict(pred: AIPrediction) -> Dict[str, Any]:
            model = getattr(pred, "ai_model", None)
            codes = {name: code for code, name in EFFICIENTNET_CLASS_MAPPING.items()}
            return {
                "id": str(pred.id),
                "image_id": str(pred.screening_image_id) if pred.screening_image_id else None,
                "predicted_class": pred.predicted_class,
                "confidence": float(pred.confidence),
                "inference_duration_ms": pred.inference_duration_ms,
                "model": {
                    "name": model.name,
                    "version": model.version,
                    "architecture": model.architecture,
                    "input_shape": model.input_shape,
                } if model else None,
                "probabilities": [
                    {
                        "class_index": p.class_index,
                        "class_name": p.class_name,
                        "class_code": codes.get(p.class_name, p.class_name),
                        "probability": float(p.probability),
                    }
                    for p in sorted(pred.probabilities or [], key=lambda x: x.class_index)
                ],
            }

        # 1. AI predictions. The leading one is the one the triage tier was based on.
        risk = getattr(screening, "risk_assessment", None)
        predictions = list(screening.ai_predictions or [])
        order = {str(image.id): position for position, image in enumerate(images)}
        predictions.sort(key=lambda p: (
            not (risk and p.id == risk.ai_prediction_id),
            order.get(str(p.screening_image_id), len(order)),
        ))
        prediction_list = [prediction_dict(p) for p in predictions]

        # 2. Detected regions
        detections = list(getattr(screening, "yolo_detections", None) or [])
        detection_list = [
            {
                "id": str(d.id),
                "image_id": str(d.screening_image_id) if d.screening_image_id else None,
                "class_name": d.detected_class,
                "confidence": float(d.confidence),
                "bbox": {
                    "x_min": float(d.bbox_x_min),
                    "y_min": float(d.bbox_y_min),
                    "x_max": float(d.bbox_x_max),
                    "y_max": float(d.bbox_y_max),
                },
            }
            for d in sorted(detections, key=lambda x: -float(x.confidence))
        ]
        detector_model = next((d.ai_model for d in detections if getattr(d, "ai_model", None)), None)

        # 3. Visual explanations
        xai_list = [
            {
                "id": str(x.id),
                "image_id": str(x.screening_image_id) if x.screening_image_id else None,
                "method": x.method,
                "target_layer": x.target_layer,
                "is_primary_user_facing": x.is_primary_user_facing,
                "heatmap_storage_path": x.heatmap_storage_path,
                "overlay_image_storage_path": x.overlay_image_storage_path,
            }
            for pred in predictions
            for x in (pred.xai_results or [])
        ]

        # 4. Triage
        risk_dict: Optional[Dict[str, Any]] = None
        if risk:
            risk_dict = {
                "risk_level": risk.risk_level,
                "risk_score": float(risk.risk_score),
                "summary": risk.summary,
                "recommended_action": risk.recommended_action,
                "contributing_factors": risk.contributing_factors,
            }

        # 5. Dentist assessments: finalized ones only
        assessments = list(getattr(screening, "dentist_assessments", None) or [])
        finalized: List[Dict[str, Any]] = []
        for da in sorted(assessments, key=lambda a: str(a.finalized_at)):
            if not da.is_finalized or not has_clinical_notes(da):
                continue
            dentist = getattr(da, "dentist", None)
            finalized.append({
                "id": str(da.id),
                "clinical_observations": da.clinical_observations,
                "diagnosis_notes": da.diagnosis_notes,
                "treatment_recommendation": da.treatment_recommendation,
                "referral_needed": da.referral_needed,
                "referral_specialty": da.referral_specialty,
                "is_finalized": True,
                "finalized_at": _iso(da.finalized_at),
                "dentist": {
                    "name": _full_name(dentist.user),
                    "specialization": dentist.specialization,
                    "license_number": dentist.license_number,
                    "clinic_name": dentist.clinic_name,
                    "clinic_address": dentist.clinic_address,
                } if dentist else {},
            })
        review_status = "reviewed" if finalized else ("in_progress" if assessments else "pending")

        # 6. Patient and background
        screening_day = (screening.created_at or datetime.datetime.now(datetime.timezone.utc)).date()
        patient_dict: Dict[str, Any] = {}
        medical: Optional[Dict[str, Any]] = None
        if patient:
            user = patient.user
            patient_dict = {
                "id": str(patient.id),
                "first_name": user.first_name if user else "",
                "last_name": user.last_name if user else "",
                "email": user.email if user else None,
                "phone_number": user.phone_number if user else None,
                "date_of_birth": _iso(patient.date_of_birth),
                "age_at_screening": _age_on(patient.date_of_birth, screening_day),
                "gender": patient.gender,
                "address": patient.address,
                "emergency_contact_name": patient.emergency_contact_name,
                "emergency_contact_phone": patient.emergency_contact_phone,
            }
            profile = getattr(patient, "medical_profile", None)
            if profile:
                medical = {
                    "medical_history": profile.medical_history,
                    "dental_history": profile.dental_history,
                    "allergies": profile.allergies,
                    "current_medications": profile.current_medications,
                    "smoking_status": profile.smoking_status,
                    "alcohol_consumption": profile.alcohol_consumption,
                    "betel_quid_user": profile.betel_quid_user,
                    "additional_notes": profile.additional_notes,
                }

        # 7. Patient-safe precautions for every category the AI reported
        precautions: List[Dict[str, Any]] = []
        for name in dict.fromkeys(p["predicted_class"] for p in prediction_list):
            try:
                precautions.append(KnowledgeService.patient_precautions(name).model_dump())
            except LookupError:
                logger.warning("No precautions stored for predicted class '%s'", name)

        appointments = [
            {
                "scheduled_start": _iso(a.scheduled_start),
                "scheduled_end": _iso(a.scheduled_end),
                "appointment_type": a.appointment_type,
                "status": a.status,
                "dentist_name": _full_name(a.dentist.user) if a.dentist else "",
            }
            for a in sorted(getattr(screening, "appointments", None) or [], key=lambda x: str(x.scheduled_start))
        ]

        snapshot: Dict[str, Any] = {
            "layout_version": PDFReportRenderer.LAYOUT_VERSION,
            "revision": revision,
            "report_number": report_number or generate_report_number(),
            "report_title": report_title,
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "generated_by": {"name": _full_name(generated_by), "role": generated_by.role} if generated_by else None,
            "screening_date": _iso(screening.created_at),
            "screening_status": screening.status,
            "total_images": len(images),
            "patient": patient_dict,
            "medical_profile": medical,
            "screening": {"id": str(screening.id), "clinical_notes": screening.clinical_notes},
            "images": [
                {
                    "id": str(i.id),
                    "storage_path": i.storage_path,
                    "file_name": i.file_name,
                    "width": i.image_width,
                    "height": i.image_height,
                    "size_bytes": i.file_size_bytes,
                    "sha256": i.image_sha256,
                    "is_primary": i.is_primary,
                    "uploaded_at": _iso(i.created_at),
                }
                for i in images
            ],
            "primary_prediction": prediction_list[0] if prediction_list else {},
            "predictions": prediction_list,
            "detections": detection_list,
            "detector": {
                "name": detector_model.name,
                "version": detector_model.version,
            } if detector_model else None,
            "xai_results": xai_list,
            "risk_assessment": risk_dict,
            "review_status": review_status,
            "dentist_assessments": finalized,
            "appointments": appointments,
            "precautions": precautions,
        }
        snapshot["clinical_fingerprint"] = _clinical_fingerprint(snapshot)
        return snapshot

    @staticmethod
    def load_report_images(snapshot: Dict[str, Any]) -> Dict[str, bytes]:
        """Fetches the photographs and explanation overlays the PDF embeds."""
        paths = [i.get("storage_path") for i in snapshot.get("images", [])]
        paths += [x.get("overlay_image_storage_path") for x in snapshot.get("xai_results", [])]
        files: Dict[str, bytes] = {}
        for path in filter(None, paths):
            try:
                files[path] = StorageService.download_screening_image(path)
            except Exception as exc:  # the report says the image is unavailable
                logger.warning("Report image could not be downloaded (%s)", type(exc).__name__)
        return files

    @classmethod
    async def generate_screening_report(
        cls,
        db: AsyncSession,
        user: User,
        screening_id: uuid.UUID,
        force_regenerate: bool = False,
        report_title: str = "Oral Health AI Screening Report",
    ) -> Report:
        """
        Generates or reuses a consolidated clinical report and PDF document for a screening.
        Enforces authorization, creates frozen snapshot, renders PDF, uploads to storage, and persists Report.
        A stored report is reused only while the screening's clinical content is unchanged.
        """
        # 1. Fetch full screening graph
        stmt = (
            select(Screening)
            .where(
                Screening.id == screening_id,
                Screening.is_deleted.is_(False),
            )
            .options(
                selectinload(Screening.images),
                selectinload(Screening.ai_predictions).selectinload(AIPrediction.probabilities),
                selectinload(Screening.ai_predictions).selectinload(AIPrediction.xai_results),
                selectinload(Screening.ai_predictions).selectinload(AIPrediction.ai_model),
                selectinload(Screening.yolo_detections).selectinload(YOLODetection.ai_model),
                selectinload(Screening.risk_assessment),
                selectinload(Screening.dentist_assessments)
                .selectinload(DentistAssessment.dentist)
                .selectinload(Dentist.user),
                selectinload(Screening.appointments).selectinload(Appointment.dentist).selectinload(Dentist.user),
                selectinload(Screening.report),
                selectinload(Screening.patient).selectinload(Patient.user),
                selectinload(Screening.patient).selectinload(Patient.medical_profile),
            )
            .execution_options(populate_existing=True)
        )
        result = await db.execute(stmt)
        screening = result.scalar_one_or_none()

        if screening is None:
            raise LookupError(f"Screening '{screening_id}' not found.")

        # 2. Check clinical access authority
        has_access = await cls.verify_user_report_access(db, user, screening)
        if not has_access:
            raise PermissionError("User is not authorized to generate or access clinical reports for this screening.")

        # 3. Assemble the snapshot; reuse the stored report if nothing clinical changed
        existing = screening.report
        report_num = existing.report_number if existing else generate_report_number()
        previous = (existing.report_data or {}) if existing else {}
        if existing and not force_regenerate:
            report_title = existing.report_title
        snapshot = cls.build_report_snapshot(
            screening=screening,
            patient=screening.patient,
            report_title=report_title,
            report_number=report_num,
            generated_by=user,
            revision=int(previous.get("revision", 0)) + 1,
        )
        if (
            existing
            and not force_regenerate
            and previous.get("clinical_fingerprint") == snapshot["clinical_fingerprint"]
        ):
            logger.info("Reusing existing report %s for screening %s", report_num, screening_id)
            return existing

        # 4. Fetch images and render PDF bytes via ReportLab, off the event loop
        images = await asyncio.to_thread(cls.load_report_images, snapshot)
        pdf_bytes = await asyncio.to_thread(PDFReportRenderer.render_pdf, snapshot, images)

        # 6. Upload PDF to Firebase Storage
        pdf_storage_path = StorageService.upload_report_pdf(
            pdf_bytes=pdf_bytes,
            patient_id=screening.patient_id,
            screening_id=screening.id,
            report_number=report_num,
        )

        # 7. Generate clinical summary text
        pred_class = snapshot.get("primary_prediction", {}).get("predicted_class", "Undetermined")
        conf_val = float(snapshot.get("primary_prediction", {}).get("confidence", 0.0)) * 100
        review_text = {
            "reviewed": "Reviewed by a dentist.",
            "in_progress": "Dentist review in progress.",
        }.get(snapshot["review_status"], "Clinical professional review pending.")
        summary_text = (
            f"Oral health screening analysis completed. AI model classification: {pred_class} ({conf_val:.1f}% model score). "
            f"Total images evaluated: {snapshot.get('total_images', 1)}. {review_text}"
        )

        # 8. Upsert Report Record in PostgreSQL
        if screening.report:
            report_record = screening.report
            report_record.report_title = report_title
            report_record.summary = summary_text
            report_record.report_data = snapshot
            report_record.pdf_storage_path = pdf_storage_path
            report_record.generated_by_id = user.id
            report_record.updated_at = datetime.datetime.now(datetime.timezone.utc)
        else:
            report_record = Report(
                id=uuid.uuid4(),
                screening_id=screening.id,
                report_number=report_num,
                generated_by_id=user.id,
                report_title=report_title,
                summary=summary_text,
                report_data=snapshot,
                pdf_storage_path=pdf_storage_path,
                created_at=datetime.datetime.now(datetime.timezone.utc),
                updated_at=datetime.datetime.now(datetime.timezone.utc),
            )
            db.add(report_record)

        # 9. Record Audit Log
        audit_entry = AuditLog(
            user_id=user.id,
            action="REPORT_GENERATED",
            resource_type="report",
            resource_id=report_num,
            details={
                "screening_id": str(screening.id),
                "patient_id": str(screening.patient_id),
                "report_number": report_num,
                "force_regenerate": force_regenerate,
            },
        )
        db.add(audit_entry)

        await db.commit()
        await db.refresh(report_record)
        logger.info("Successfully persisted clinical report %s for screening %s", report_num, screening.id)

        return report_record

    @classmethod
    async def get_screening_report(
        cls,
        db: AsyncSession,
        user: User,
        screening_id: uuid.UUID,
    ) -> Report:
        """
        Retrieves the report for a screening session with authorization checking and audit logging.
        """
        stmt = (
            select(Screening)
            .where(Screening.id == screening_id, Screening.is_deleted.is_(False))
            .options(selectinload(Screening.report))
        )
        screening = (await db.execute(stmt)).scalar_one_or_none()

        if screening is None:
            raise LookupError(f"Clinical report for screening '{screening_id}' not found.")

        has_access = await cls.verify_user_report_access(db, user, screening)
        if not has_access:
            raise PermissionError("User is not authorized to view this clinical report.")

        if screening.report is None:
            raise LookupError(f"Clinical report for screening '{screening_id}' not found.")

        # Log viewing event
        audit_entry = AuditLog(
            user_id=user.id,
            action="REPORT_VIEWED",
            resource_type="report",
            resource_id=screening.report.report_number,
            details={"screening_id": str(screening.id)},
        )
        db.add(audit_entry)
        await db.commit()

        return screening.report

    @classmethod
    async def get_report_by_id(
        cls,
        db: AsyncSession,
        user: User,
        report_id: uuid.UUID,
    ) -> Report:
        """
        Retrieves a report by its primary UUID with authorization checking and audit logging.
        """
        stmt = (
            select(Report)
            .where(Report.id == report_id)
            .options(selectinload(Report.screening))
        )
        report = (await db.execute(stmt)).scalar_one_or_none()

        if report is None:
            raise LookupError(f"Report '{report_id}' not found.")

        has_access = await cls.verify_user_report_access(db, user, report.screening)
        if not has_access:
            raise PermissionError("User is not authorized to view this clinical report.")

        audit_entry = AuditLog(
            user_id=user.id,
            action="REPORT_VIEWED",
            resource_type="report",
            resource_id=report.report_number,
            details={"report_id": str(report.id)},
        )
        db.add(audit_entry)
        await db.commit()

        return report

    @classmethod
    async def get_report_pdf_bytes(
        cls,
        db: AsyncSession,
        user: User,
        report_id: uuid.UUID,
    ) -> Tuple[bytes, str]:
        """
        Downloads and returns the PDF binary data for an authorized user along with filename.
        """
        report = await cls.get_report_by_id(db, user, report_id)
        # Rebuild first if a dentist assessment or new result arrived since it was made.
        report = await cls.generate_screening_report(db, user, report.screening_id)

        if not report.pdf_storage_path:
            raise LookupError("PDF document has not been compiled for this report.")

        pdf_bytes = StorageService.download_report_pdf(report.pdf_storage_path)

        audit_entry = AuditLog(
            user_id=user.id,
            action="REPORT_DOWNLOADED",
            resource_type="report",
            resource_id=report.report_number,
            details={"report_id": str(report.id), "storage_path": report.pdf_storage_path},
        )
        db.add(audit_entry)
        await db.commit()

        safe_filename = f"{report.report_number}.pdf"
        return pdf_bytes, safe_filename
