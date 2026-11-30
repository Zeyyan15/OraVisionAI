# 1. Project overview, purpose, and inspection scope

**OraVisionAI is an AI-assisted oral health screening and dental teleconsultation platform with web and mobile clients.** Patients submit oral photographs, receive automated classification and localization findings, view explanations and screening guidance, and connect with dentists for professional assessment and consultation.

The implemented system separates automated findings from dentist-authored observations, diagnosis notes, treatment recommendations, and referrals.

Evidence: [AIInferenceService](/D:/ISSM/OravisionAI/backend/app/services/ai_inference_service.py), [DentistAssessmentService](/D:/ISSM/OravisionAI/backend/app/services/dentist_assessment_service.py), and [AppRoutes](/D:/ISSM/OravisionAI/frontend/src/routes/AppRoutes.tsx).

## 1.1 Read-only inspection boundary

No project files were created, modified, deleted, or refactored during the codebase inspection. Inspection used file reads, directory searches, Python AST parsing, and model archive metadata inspection. Application services, migrations, training, builds, and tests were **not executed**. This document was subsequently created at the user's request from that read-only report.

Accordingly:

- **IMPLEMENTED** means substantive source implementation exists.
- **PARTIALLY IMPLEMENTED** means implementation exists but has a missing interface, integration gap, or identifiable limitation.
- **PLANNED** means project documentation explicitly describes deferred functionality.
- **NOT FOUND** means no implementation was located in the inspected project.

These statuses establish source-level implementation, not successful live execution or clinical validation.

## 1.2 Accessible components

| Directory | Observed contents and role |
|---|---|
| `frontend/` | React web application for patients, dentists, and administrators |
| `backend/` | FastAPI application, ORM models, schemas, services, migrations, scripts, and tests |
| `mobile/` | Expo/React Native application for patients and dentists; Android native project also present |
| `ai_models/` | Accessible `.keras` classifier and `.pt` detector artifacts |
| `docs/` | Database, API, implementation-phase, storage, and verification documentation |
| `external_xai_validation/` | Contact-sheet image and sample PDF; no validation source pipeline |
| `scratch/` | Historical validation scripts, endpoint inventories, browser checks, and development utilities |
| `brag-output/` | Promotional video composition, demo server, fixtures, scripts, and generated assets |

Only **one repository root** was found. Web, backend, mobile, and models are components of this workspace, rather than separately discovered repositories.

The first-party source readability check reported no read errors in backend application/scripts/tests, frontend source, mobile source/tests, documentation, or scratch text files. Dependency trees, caches, generated bundles, and the stored demo browser profile were not exhaustively audited as application source.

## 1.3 Missing or unavailable material

The following were not available as accessible project implementations:

- Original training datasets and annotation directories.
- `7Teeth_TransferLearning.ipynb` and `OravisionAI_7TeethDataset_EDA.ipynb`, referenced by the AI documentation.
- The YOLO training dataset referenced inside its checkpoint at `/content/oravisionai_yolo/yolo_dataset/data.yaml`.
- Historical checkout `C:\Users\hp\Desktop\OravisionAI\backend`, referenced by scratch scripts; that location was not accessible/present.
- External Firebase, Supabase, Stream, EAS, and production hosting consoles.
- Live database schema/data verification and actual cloud deployment state.

Evidence: [phase_9b_ai_inference.md](/D:/ISSM/OravisionAI/docs/backend/phase_9b_ai_inference.md), [validate_phase9b.py](/D:/ISSM/OravisionAI/scratch/validate_phase9b.py), and checkpoint metadata in [oravisionai_yolo.pt](/D:/ISSM/OravisionAI/ai_models/oravisionai_yolo.pt).

# 2. Technology stack and frameworks

| Layer | Actual implementation |
|---|---|
| Web client | React 18, TypeScript, React Router 6, Vite 5 |
| Web styling | Tailwind CSS 3, custom CSS, Lucide icons, `clsx`, `tailwind-merge` |
| Web state | React Context and custom hooks |
| Mobile client | Expo SDK 57, React Native 0.86, React 19, Expo Router |
| Mobile capabilities | Camera/image picker, document picker, file system, sharing, AsyncStorage |
| API | Python, FastAPI, Uvicorn, Pydantic 2, Pydantic Settings |
| ORM/database access | SQLAlchemy 2 asynchronous sessions, `asyncpg` |
| Database migrations | Alembic; synchronous migration configuration using PostgreSQL driver |
| Database | PostgreSQL |
| Authentication | Firebase client SDKs and Firebase Admin SDK |
| Object storage | Supabase Storage REST API through HTTPX |
| Classifier | TensorFlow/Keras EfficientNetB0 with custom classification head |
| Detector | Ultralytics/PyTorch YOLO11n checkpoint |
| Image processing | Pillow, NumPy; additional image/scientific dependencies declared |
| PDF generation | ReportLab |
| Live calls | Stream server SDK, Stream web/mobile video SDKs, native WebRTC |
| Screening worker | Python multiprocessing with process-local job registry |
| Testing | Python `unittest`/mock-based scripts; mobile Node test runner through `tsx` |

Evidence: [frontend/package.json](/D:/ISSM/OravisionAI/frontend/package.json), [mobile/package.json](/D:/ISSM/OravisionAI/mobile/package.json), [requirements.txt](/D:/ISSM/OravisionAI/backend/requirements.txt), and [db/session.py](/D:/ISSM/OravisionAI/backend/app/db/session.py).

**Documentation corrections:** Firebase Storage and Framer Motion appear in the root README, but current application storage uses Supabase, and Framer Motion is not a declared web dependency.

# 3. Implemented user roles and permissions

The database permits exactly three roles: `patient`, `dentist`, and `admin`.

Evidence: [User](/D:/ISSM/OravisionAI/backend/app/models/user.py), constraint `chk_users_role`.

| Actor | Implemented permissions |
|---|---|
| Unauthenticated visitor | Public web pages, Firebase registration/login interfaces, API root/health information, XAI method catalog |
| Patient | Own screenings, uploads, inference, XAI, review requests, own profiles, bookings, authorized reports, conversations, consultations, notifications |
| Dentist | Professional profile, verification submission, availability, assigned appointments, authorized patient cases, clinical assessments, conversations, report sharing, consultations |
| Admin | User status management, dentist verification review, audit inspection, analytics, model registry inspection, and administrative access allowed by individual clinical services |

## 3.1 Important authorization details

- Role dependencies require an **exact role**. Admin is not automatically a substitute for `require_patient` or `require_dentist`.
- Protected operational routes generally require an active application account.
- Public registration rejects `admin`.
- New accounts default to patient unless dentist onboarding is requested.
- Existing patient accounts may transition to dentist during onboarding when the service finds no screening records.
- Dentist clinical review requires dentist role, approved verification, an active patient–dentist relationship, and an assessment/review assignment or appointment linked to that screening.
- Report and risk services have **broader dentist checks**: an active relationship is sufficient in their access helpers; they do not repeat the full screening-review verification/case checks.
- Mobile explicitly rejects admin accounts and directs administration to the website.
- Stream-token issuance also permits admin through its explicit administrative branch.

Evidence: [require_role / get_current_active_user](/D:/ISSM/OravisionAI/backend/app/core/auth.py), [sync_user_profile](/D:/ISSM/OravisionAI/backend/app/api/users.py), [UserService.sync_firebase_user](/D:/ISSM/OravisionAI/backend/app/services/user_service.py), [DentistAssessmentService.verify_dentist_clinical_access](/D:/ISSM/OravisionAI/backend/app/services/dentist_assessment_service.py), [ReportService.verify_user_report_access](/D:/ISSM/OravisionAI/backend/app/services/report_service.py), [RiskAssessmentService.verify_user_screening_access](/D:/ISSM/OravisionAI/backend/app/services/risk_assessment_service.py), and [SessionProvider](/D:/ISSM/OravisionAI/mobile/src/context/Session.tsx).

# 4. Modules, features, and implementation status

| Module/feature | Status | Evidence and qualification |
|---|---|---|
| Email/password registration and login | IMPLEMENTED | Web `AuthProvider`; mobile `SessionProvider` |
| Firebase identity ↔ application user synchronization | IMPLEMENTED | `UserService.sync_firebase_user` |
| Role-protected web portals | IMPLEMENTED | `ProtectedRoute`, `AppRoutes` |
| Patient/dentist mobile application | IMPLEMENTED | `mobile/src/app`, `SessionProvider` |
| Google sign-in | PLANNED/documented intent | Root README mentions it; no application sign-in handler found |
| Password reset, MFA, email-verification flow | NOT FOUND | No corresponding implemented application workflow located |
| Patient demographic and medical-profile API | IMPLEMENTED | `patients.py`, `PatientService` |
| Patient profile/medical-history editor in clients | PARTIALLY IMPLEMENTED | Backend exists; no corresponding complete web/mobile editor located |
| Screening creation/history/soft deletion | IMPLEMENTED | `ScreeningService`, screening pages |
| Image validation and upload | IMPLEMENTED | `StorageService.validate_image_file`, `attach_screening_image` |
| Seven-class classification | IMPLEMENTED | `AIInferenceService.classify_image`; accessible Keras artifact |
| Lesion-region detection | IMPLEMENTED, with metadata mismatch | `detect_lesions`; checkpoint has one class `item` |
| Six XAI algorithm interfaces | PARTIALLY IMPLEMENTED | Algorithms exist; nested-model target lookup and algorithm limitations discussed in §11 |
| Deterministic clinical context/triage | IMPLEMENTED | `RiskAssessmentService.evaluate_clinical_context` |
| PDF report generation/download | IMPLEMENTED | `ReportService`, `PDFReportRenderer` |
| Professional review request | IMPLEMENTED | `request_screening_review`; creates an initial assessment draft |
| Dentist draft/final assessment | IMPLEMENTED | `create_assessment`, `update_assessment` |
| Dentist verification review | IMPLEMENTED | `DentistService`, `AdminService` |
| Verification document binary upload | NOT FOUND | Submission accepts an existing URL and metadata |
| Dentist availability | IMPLEMENTED backend/mobile; partial web interface | `DentistAvailabilityService`, mobile `ProfessionalAccount` |
| Appointment booking/lifecycle | IMPLEMENTED | `AppointmentService` |
| Rescheduling to a new date/time | PARTIALLY IMPLEMENTED | `rescheduled` status exists; no complete rebooking/time-edit workflow found |
| Consultation lifecycle and Stream audio/video | IMPLEMENTED source integration | `ConsultationService`, `StreamService`, client call components |
| Native mobile call readiness | PARTIALLY IMPLEMENTED | Development build needed; checked-in Android microphone configuration conflicts with call requirements |
| Application messaging | IMPLEMENTED | PostgreSQL-backed REST conversations/messages |
| Stream Chat synchronization | PLANNED | Generated Stream-named IDs exist, but no chat SDK integration found |
| Image/PDF chat attachments | IMPLEMENTED | `MessageAttachment`, upload service/routes |
| Dentist-to-patient report sharing | IMPLEMENTED | `share_report_in_conversation` |
| In-app notifications/read states | IMPLEMENTED | `NotificationService`, client notification interfaces |
| Push/email/SMS notifications | PLANNED | Explicitly deferred in notification documentation |
| Admin analytics/audit/model catalog | IMPLEMENTED | `AdminAnalyticsService`, admin pages |
| Admin user-status interface | PARTIALLY IMPLEMENTED | API exists; dedicated user-management web route/page not found |
| Model upload, training, promotion, activation API | NOT FOUND | Registry interface is read-only |
| Distributed jobs/rate limiting | NOT FOUND | Current mechanisms are process-local |
| Production hosting automation | NOT FOUND | No deployment pipeline/container/orchestrator configuration located |

Primary UI evidence: [AppRoutes](/D:/ISSM/OravisionAI/frontend/src/routes/AppRoutes.tsx), [mobile API bindings](/D:/ISSM/OravisionAI/mobile/src/api/index.ts), and [mobile account screen](/D:/ISSM/OravisionAI/mobile/src/app/(tabs)/account.tsx).

# 5. Complete patient workflows

## 5.1 Registration and login

1. Patient enters registration details.
2. Client creates a Firebase email/password account.
3. Client updates Firebase display name.
4. Client sends the Firebase ID token to `/api/users/sync`, requesting patient onboarding.
5. Backend verifies Firebase identity and creates/synchronizes `User` and `Patient`.
6. Client loads the application profile and enters the patient interface.
7. Subsequent requests include a Firebase bearer token.

Mobile additionally stores pending registration metadata so failed backend synchronization can be retried.

Evidence: [AuthProvider.register / login](/D:/ISSM/OravisionAI/frontend/src/context/AuthContext.tsx), [SessionProvider](/D:/ISSM/OravisionAI/mobile/src/context/Session.tsx), and [UserService.sync_firebase_user](/D:/ISSM/OravisionAI/backend/app/services/user_service.py).

## 5.2 Web screening

The web application uses a staged request workflow:

1. Enter optional clinical notes.
2. Create a screening.
3. Select an oral photograph.
4. Upload it to the screening.
5. Invoke `/run-ai`.
6. Navigate to results after inference succeeds.
7. View classification, probabilities, detections, explanations, triage, and dentist review information.
8. Generate individual XAI methods and reports through their actions.
9. Download an authorized report PDF.
10. Discard/delete a screening through soft deletion.

Inference automatically attempts triage generation. The web wizard does **not** use the multiprocessing `/workflow` endpoint for this flow.

Evidence: [NewScreeningPage.handleCreateSession / handleUploadAndRunAI / handleRunAI](/D:/ISSM/OravisionAI/frontend/src/pages/patient/NewScreeningPage.tsx), [useScreening](/D:/ISSM/OravisionAI/frontend/src/hooks/useScreening.ts), and [ScreeningResultsPage](/D:/ISSM/OravisionAI/frontend/src/pages/patient/ScreeningResultsPage.tsx).

## 5.3 Mobile screening

1. Capture or select an image and enter notes.
2. Create a screening.
3. Prepare actual image bytes in multipart form data.
4. Start `/screenings/{id}/workflow`.
5. Poll worker progress, approximately every 2.5 seconds.
6. Read saved results as stages complete.
7. Worker performs upload → inference → XAI → triage → PDF generation.
8. Optional output failures produce warnings while preserving successful results.
9. Cancel aborts client requests and requests server worker termination.
10. Completed stages remain stored.

Cancellation is represented as `cancelled` in workflow responses, but persisted screening status is `failed` with a cancellation message.

Evidence: [ScreeningRun.start / cancel](/D:/ISSM/OravisionAI/mobile/src/utils/screeningRun.ts), [screening workflow routes](/D:/ISSM/OravisionAI/backend/app/api/screenings.py:66), and [WorkflowRegistry / _run](/D:/ISSM/OravisionAI/backend/app/services/screening_workflow.py).

## 5.4 Request professional review

1. Patient selects a dentist.
2. Backend verifies screening ownership and an active, approved target dentist.
3. Backend creates/reactivates the patient–dentist relationship.
4. Backend creates an unfinalized `DentistAssessment` containing pending-evaluation text, or returns an existing assessment.
5. Audit and notification records are generated.
6. Dentist sees the assigned review.
7. Patient can retrieve the resulting professional assessment.

There is **no separate review-request entity**. A draft assessment represents the pending request.

Evidence: [DentistAssessmentService.request_screening_review](/D:/ISSM/OravisionAI/backend/app/services/dentist_assessment_service.py), [DentistReviewCard](/D:/ISSM/OravisionAI/frontend/src/components/screening/DentistReviewCard.tsx).

## 5.5 Book and attend an appointment

1. Browse approved dentists.
2. Inspect weekly availability.
3. Select a future slot and appointment type.
4. Optionally link an owned screening where the client supports it.
5. Backend checks availability coverage, exact duration, grid alignment, and overlapping bookings.
6. Backend establishes/reactivates the relationship.
7. Appointment is created as `requested`.
8. Assigned dentist confirms or rejects it.
9. Patient may cancel with a reason.
10. Dentist creates the consultation for a confirmed appointment.
11. Patient obtains Stream credentials and joins the consultation room.
12. Dentist starts and ends the clinical session.

Evidence: [AppointmentService.create_appointment](/D:/ISSM/OravisionAI/backend/app/services/appointment_service.py:83), [ConsultationService](/D:/ISSM/OravisionAI/backend/app/services/consultation_service.py), [BookAppointmentModal](/D:/ISSM/OravisionAI/frontend/src/components/patient/BookAppointmentModal.tsx), and [mobile appointment API](/D:/ISSM/OravisionAI/mobile/src/api/index.ts).

**Client distinction:** the mobile booking binding does not include `screening_id`, so screening-linked booking is not uniformly exposed across clients.

## 5.6 Messaging and notifications

Patients can initiate/reactivate an authorized dentist conversation, send text and attachments, read history, mark incoming messages read, receive dentist-shared reports, and read notifications.

Conversation initiation requires an active relationship or a qualifying appointment. It is not an unrestricted public chat directory.

Evidence: [ConversationService.create_or_reactivate_for_patient / send_message / mark_messages_read](/D:/ISSM/OravisionAI/backend/app/services/conversation_service.py), [useConversations](/D:/ISSM/OravisionAI/frontend/src/hooks/useConversations.ts), and [NotificationService](/D:/ISSM/OravisionAI/backend/app/services/notification_service.py).

# 6. Complete doctor/dentist workflows

“Doctor” in the mobile UI maps to the backend role **`dentist`**.

## 6.1 Onboarding and verification

1. Register through Firebase with dentist onboarding.
2. Backend creates a dentist profile with pending verification and generated `PENDING-…` license number.
3. Dentist edits professional information.
4. Dentist submits document type, existing document URL, filename, and optional size.
5. Admin approves or rejects the submission.
6. Approval updates verification metadata and attempts to provision weekday availability.
7. Clinical functions enforce their relevant approval checks.

The application does not upload the verification document binary or automatically verify it against a licensing authority. The ordinary dentist update schema also does not expose `license_number`.

Evidence: [UserService.sync_firebase_user](/D:/ISSM/OravisionAI/backend/app/services/user_service.py), [DentistVerificationCreate / DentistUpdate](/D:/ISSM/OravisionAI/backend/app/schemas/dentist.py), [DentistService.submit_verification](/D:/ISSM/OravisionAI/backend/app/services/dentist_service.py), and [AdminService.approve_dentist_verification](/D:/ISSM/OravisionAI/backend/app/services/admin_service.py).

## 6.2 Availability

Approved dentists can create, list, update, and delete weekly windows through the API. Mobile exposes adding and activating/pausing windows.

Approval can provision Monday–Friday 09:00–17:00 defaults for missing weekdays. The mobile interface labels schedule times as UTC.

Evidence: [DentistAvailabilityService](/D:/ISSM/OravisionAI/backend/app/services/dentist_availability_service.py), especially `ensure_default_availability`, and [ProfessionalAccount](/D:/ISSM/OravisionAI/mobile/src/app/(tabs)/account.tsx).

## 6.3 Clinical review

1. View pending reviews and patient cases.
2. Open an authorized screening.
3. Backend assembles patient context, images, AI findings, probabilities, YOLO regions, XAI, triage, assessments, and linked appointment context.
4. Dentist records observations, diagnosis notes, treatment recommendations, and referral information.
5. Save a draft or finalize.
6. Finalized assessments are locked by service logic.
7. Patient receives assessment notification where generated successfully.

Evidence: [DentistAssessmentService.get_screening_for_review / create_assessment / update_assessment](/D:/ISSM/OravisionAI/backend/app/services/dentist_assessment_service.py) and [DentistAssessmentForm](/D:/ISSM/OravisionAI/frontend/src/components/dentist/DentistAssessmentForm.tsx).

An initial patient review request already creates the draft; the dentist updates that draft rather than creating a second assessment.

## 6.4 Appointment management

Implemented transitions include:

| Current state | Supported next action/state |
|---|---|
| `requested` | Confirm, reject/cancel |
| `confirmed` | `in_progress`, `completed`, `rescheduled`, `no_show`, cancel |
| `in_progress` | Complete or cancel through applicable endpoint |
| Terminal states | Further lifecycle changes rejected |

Terminal states are `completed`, `cancelled`, `rescheduled`, and `no_show`.

Rejection stores `cancelled` with reason and actor; there is no `rejected` appointment state.

Evidence: [AppointmentService.confirm_appointment / reject_appointment / update_appointment_status / cancel_appointment](/D:/ISSM/OravisionAI/backend/app/services/appointment_service.py).

## 6.5 Teleconsultation

1. Dentist initializes a consultation for a confirmed appointment.
2. Participants enter the same server-identified Stream call.
3. Dentist starts the consultation, synchronizing appointment status to `in_progress`.
4. Participants control microphone/camera and may leave the media room.
5. Dentist ends the session with optional clinical summary.
6. Backend stores timestamps/duration and completes the appointment.

Leaving the Stream call and ending the clinical consultation are separate actions.

A failed consultation is an independent terminal consultation state; the failure operation does not change appointment status. Patients can report failure only while the consultation is scheduled.

Evidence: [ConsultationService.create_consultation / start_consultation / end_consultation / fail_consultation](/D:/ISSM/OravisionAI/backend/app/services/consultation_service.py), [StreamVideoContainer](/D:/ISSM/OravisionAI/frontend/src/components/consultation/StreamVideoContainer.tsx), and [LiveCall.web](/D:/ISSM/OravisionAI/mobile/src/components/LiveCall.web.tsx).

## 6.6 Communication and reports

Dentists can message authorized patients, send image/PDF attachments, and share existing reports belonging to the patient in that conversation. Report sharing is dentist-only.

Evidence: [ConversationService.create_or_reactivate_for_dentist / share_report_in_conversation / get_shareable_reports_for_dentist](/D:/ISSM/OravisionAI/backend/app/services/conversation_service.py).

# 7. Admin workflows

## 7.1 Implemented administrative operations

- List/filter users and inspect individual accounts.
- Activate/deactivate accounts.
- Inspect pending dentist verification submissions.
- Approve/reject submissions and record review information.
- Inspect audit logs with sensitive detail redaction.
- View platform overview, screening analytics, AI telemetry, and telehealth analytics.
- Inspect registered model metadata.

Evidence: [AdminService](/D:/ISSM/OravisionAI/backend/app/services/admin_service.py), [AdminAnalyticsService](/D:/ISSM/OravisionAI/backend/app/services/admin_analytics_service.py), and [admin routes](/D:/ISSM/OravisionAI/backend/app/api/admin.py).

## 7.2 Interface and provisioning limitations

- Admin is provisioned through a script, not public registration.
- Web routes exist for dashboard, verifications, audits, analytics, model catalog, and notifications.
- A dedicated web user-management page was not found, despite implemented user APIs.
- Model administration is a read-only catalog; no model upload/promotion/training endpoints were found.
- No mobile admin interface exists.

Evidence: [provision_admin.py](/D:/ISSM/OravisionAI/backend/scripts/provision_admin.py), [AppRoutes](/D:/ISSM/OravisionAI/frontend/src/routes/AppRoutes.tsx), and `AdminAnalyticsService.list_ai_models / get_ai_model_by_id`.

# 8. Backend architecture and actual API endpoints

## 8.1 Architecture

The backend is a **modular monolith**:

`FastAPI routes → authentication/rate-limit dependencies → domain services → SQLAlchemy/PostgreSQL and external adapters`

Supporting responsibilities:

- `schemas/`: request/response validation.
- `models/`: ORM persistence definitions.
- `services/`: business rules and orchestration.
- `core/`: configuration, Firebase, authorization, exceptions, security, logging.
- `db/`: engine and session lifecycle.
- `screening_workflow.py`: child-process orchestration.

It is not implemented as separate authentication, inference, messaging, or reporting microservices.

Evidence: [main.py](/D:/ISSM/OravisionAI/backend/app/main.py), [api_router](/D:/ISSM/OravisionAI/backend/app/api/__init__.py), and [get_db](/D:/ISSM/OravisionAI/backend/app/db/session.py).

## 8.2 Endpoint inventory

There are **98 domain HTTP operations** registered under `/api`, plus application root and health endpoints.

All paths below include their actual `/api` prefix. Combined methods indicate separate operations. Handler/service names identify implementation evidence.

### 8.2.1 Application, identity, and users

Source: [main.py](/D:/ISSM/OravisionAI/backend/app/main.py), [auth.py](/D:/ISSM/OravisionAI/backend/app/api/auth.py), [users.py](/D:/ISSM/OravisionAI/backend/app/api/users.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/` | `root` |
| GET | `/health` | `health_check` |
| GET | `/api/auth/me` | `get_current_user_identity` |
| GET | `/api/users/me` | `get_my_user_profile` |
| POST | `/api/users/sync` | `sync_user_profile` |
| GET | `/api/users/me/patient-access` | `verify_patient_access` |
| GET | `/api/users/me/dentist-access` | `verify_dentist_access` |
| GET | `/api/users/me/admin-access` | `verify_admin_access` |

There is no custom backend password-login or registration endpoint: Firebase handles credentials.

### 8.2.2 Patient profiles

Source: [patients.py](/D:/ISSM/OravisionAI/backend/app/api/patients.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/api/patients/me` | `get_my_patient_profile` |
| PATCH | `/api/patients/me` | `update_my_patient_profile` |
| GET | `/api/patients/me/medical-profile` | `get_my_medical_profile` |
| POST | `/api/patients/me/medical-profile` | `create_my_medical_profile` |
| PATCH | `/api/patients/me/medical-profile` | `update_my_medical_profile` |

### 8.2.3 Dentists and availability

Source: [dentists.py](/D:/ISSM/OravisionAI/backend/app/api/dentists.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/api/dentists` | `list_approved_dentists` |
| GET | `/api/dentists/me` | `get_my_dentist_profile` |
| PATCH | `/api/dentists/me` | `update_my_dentist_profile` |
| GET | `/api/dentists/me/verification` | `get_my_verification_status` |
| POST | `/api/dentists/me/verification` | `submit_my_verification` |
| POST | `/api/dentists/me/availability` | `create_my_availability` |
| GET | `/api/dentists/me/availability` | `list_my_availability` |
| PATCH | `/api/dentists/me/availability/{availability_id}` | `update_my_availability` |
| DELETE | `/api/dentists/me/availability/{availability_id}` | `delete_my_availability` |
| GET | `/api/dentists/{dentist_id}/availability` | `get_dentist_public_availability` |
| POST | `/api/dentists/{dentist_id}/appointments` | `book_appointment_with_dentist` |
| GET | `/api/dentists/me/reviews` | `list_my_pending_reviews` |
| GET | `/api/dentists/me/patient-cases` | `list_my_patient_cases` |
| GET | `/api/dentists/my-practitioners` | `list_my_practitioners` |

### 8.2.4 Screenings, inference, XAI, review, and artifacts

Source: [screenings.py](/D:/ISSM/OravisionAI/backend/app/api/screenings.py). Here, `S = /api/screenings/{screening_id}`.

| Method | Path | Handler |
|---|---|---|
| POST | `/api/screenings` | `create_screening` |
| GET | `/api/screenings` | `list_screenings` |
| GET | `S` | `get_screening_detail` |
| DELETE | `S` | `delete_screening` |
| POST | `S/images` | `upload_screening_image` |
| POST | `S/run-ai` | `run_screening_ai_inference` |
| POST | `S/workflow` | `start_screening_workflow` |
| GET | `S/workflow` | `screening_workflow_status` |
| POST | `S/workflow/cancel` | `cancel_screening_workflow` |
| GET | `S/xai` | `get_screening_xai` |
| POST | `S/xai` | `generate_screening_xai` |
| POST | `S/xai/{method}` | `generate_screening_xai_method` |
| POST | `S/report` | `generate_screening_report` |
| GET | `S/report` | `get_screening_report` |
| POST | `S/risk-assessment` | `generate_screening_risk_assessment` |
| GET | `S/risk-assessment` | `get_screening_risk_assessment` |
| GET | `S/review` | `review_screening_findings` |
| POST | `S/request-review` | `request_screening_review` |
| POST | `S/assessment` | `create_dentist_assessment` |
| GET | `S/assessment` | `get_dentist_assessment` |
| PATCH | `S/assessment` | `update_dentist_assessment` |
| GET | `S/artifacts/signed-url?path=…` | `get_artifact_signed_url` |

Additional endpoints:

| Method | Path | Handler |
|---|---|---|
| GET | `/api/xai/methods` | `list_xai_methods` |
| GET | `/api/reports/{report_id}` | `get_report_by_id` |
| GET | `/api/reports/{report_id}/download` | `download_report_pdf` |

Sources: [xai.py](/D:/ISSM/OravisionAI/backend/app/api/xai.py), [reports.py](/D:/ISSM/OravisionAI/backend/app/api/reports.py).

### 8.2.5 Appointments

Source: [appointments.py](/D:/ISSM/OravisionAI/backend/app/api/appointments.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/api/appointments` | `list_appointments` |
| GET | `/api/appointments/{appointment_id}` | `get_appointment` |
| PATCH | `/api/appointments/{appointment_id}/status` | `update_appointment_status` |
| PATCH | `/api/appointments/{appointment_id}/cancel` | `cancel_appointment` |
| POST | `/api/appointments/{appointment_id}/confirm` | `confirm_appointment` |
| POST | `/api/appointments/{appointment_id}/reject` | `reject_appointment` |

### 8.2.6 Consultations

Source: [consultations.py](/D:/ISSM/OravisionAI/backend/app/api/consultations.py).

| Method | Path | Handler |
|---|---|---|
| POST | `/api/appointments/{appointment_id}/consultation` | `create_consultation_for_appointment` |
| GET | `/api/appointments/{appointment_id}/consultation` | `get_consultation_for_appointment` |
| GET | `/api/consultations` | `list_consultations` |
| GET | `/api/consultations/{consultation_id}` | `get_consultation` |
| PATCH | `/api/consultations/{consultation_id}/start` | `start_consultation` |
| PATCH | `/api/consultations/{consultation_id}/end` | `end_consultation` |
| PATCH | `/api/consultations/{consultation_id}/fail` | `fail_consultation` |
| POST | `/api/consultations/{consultation_id}/stream-token` | `get_consultation_stream_token` |
| GET | `/api/consultations/{consultation_id}/stream-token` | `get_consultation_stream_token_get` |

### 8.2.7 Conversations, messages, attachments, and report sharing

Source: [conversations.py](/D:/ISSM/OravisionAI/backend/app/api/conversations.py). Here, `C = /api/conversations/{conversation_id}`.

| Method | Path | Handler |
|---|---|---|
| POST | `/api/dentists/{dentist_id}/conversations` | `create_conversation_with_dentist` |
| POST | `/api/patients/{patient_id}/conversations` | `create_conversation_with_patient` |
| GET | `/api/conversations` | `list_conversations` |
| GET | `C` | `get_conversation` |
| PATCH | `C/archive` | `archive_conversation` |
| POST | `C/messages` | `send_message` |
| GET | `C/messages` | `list_messages` |
| GET | `C/messages/{message_id}` | `get_message` |
| PATCH | `C/read` | `mark_messages_read` |
| POST | `C/messages/upload` | `upload_message_attachments` |
| GET | `/api/messages/attachments/{attachment_id}/url` | `get_attachment_signed_url` |
| POST | `C/share-report` | `share_report_in_conversation` |
| GET | `C/shareable-reports` | `get_shareable_reports` |

### 8.2.8 Notifications

Source: [notifications.py](/D:/ISSM/OravisionAI/backend/app/api/notifications.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/api/notifications` | `list_notifications` |
| GET | `/api/notifications/unread-count` | `get_unread_count` |
| GET | `/api/notifications/{id}` | `get_notification` |
| PATCH | `/api/notifications/{id}/read` | `mark_notification_read` |
| PATCH | `/api/notifications/read-all` | `mark_all_notifications_read` |

### 8.2.9 Administration

Source: [admin.py](/D:/ISSM/OravisionAI/backend/app/api/admin.py).

| Method | Path | Handler |
|---|---|---|
| GET | `/api/admin/users` | `list_users` |
| GET | `/api/admin/users/{user_id}` | `get_user_detail` |
| PATCH | `/api/admin/users/{user_id}/status` | `update_user_status` |
| GET | `/api/admin/dentist-verifications` | `list_dentist_verifications` |
| GET | `/api/admin/dentist-verifications/{verification_id}` | `get_dentist_verification_detail` |
| POST | `/api/admin/dentist-verifications/{verification_id}/approve` | `approve_dentist_verification` |
| POST | `/api/admin/dentist-verifications/{verification_id}/reject` | `reject_dentist_verification` |
| GET | `/api/admin/audit-logs` | `list_audit_logs` |
| GET | `/api/admin/audit-logs/{audit_log_id}` | `get_audit_log_detail` |
| GET | `/api/admin/analytics/overview` | `get_platform_overview` |
| GET | `/api/admin/analytics/screenings` | `get_screening_analytics` |
| GET | `/api/admin/analytics/ai-telemetry` | `get_ai_telemetry` |
| GET | `/api/admin/analytics/telehealth` | `get_telehealth_analytics` |
| GET | `/api/admin/ai-models` | `list_ai_models` |
| GET | `/api/admin/ai-models/{model_id}` | `get_ai_model_detail` |

# 9. Database technology, entities, fields, and relationships

## 9.1 Persistence technology

The source defines a PostgreSQL schema using:

- UUID primary and foreign keys.
- Time-zone-aware timestamps.
- JSONB for flexible structured data.
- Numeric columns for probabilities, coordinates, and triage index.
- Foreign-key deletion rules, unique constraints, indexes, and check constraints.

The local configuration points to PostgreSQL on port **5433**. Actual database contents and migration application were not queried.

Evidence: [get_engine / get_session_factory](/D:/ISSM/OravisionAI/backend/app/db/session.py), [initial migration](/D:/ISSM/OravisionAI/backend/alembic/versions/001_initial_database_schema.py), and [second migration](/D:/ISSM/OravisionAI/backend/alembic/versions/002_chat_attachments_and_report_share.py).

The initial migration creates **23 tables**. The second adds `message_attachments`, making **24 current ORM entities**. Documentation and the models package docstring still referring to 23 are outdated.

## 9.2 Complete field inventory

Every entity below has an `id` UUID primary key.

Timestamp shorthand:

- **C/U:** `created_at`, `updated_at`
- **C:** `created_at`
- Other timestamps are explicitly listed.

| Entity/table — source class | Fields in addition to `id` |
|---|---|
| [User / users](/D:/ISSM/OravisionAI/backend/app/models/user.py) | `firebase_uid`, `email`, `role`, `first_name`, `last_name`, `phone_number`, `avatar_url`, `is_active`, `is_email_verified`, C/U |
| [Patient / patients](/D:/ISSM/OravisionAI/backend/app/models/patient.py) | `user_id`, `date_of_birth`, `gender`, `emergency_contact_name`, `emergency_contact_phone`, `address`, C/U |
| [PatientMedicalProfile / patient_medical_profiles](/D:/ISSM/OravisionAI/backend/app/models/patient_medical_profile.py) | `patient_id`, `medical_history`, `dental_history`, `allergies`, `current_medications`, `smoking_status`, `alcohol_consumption`, `betel_quid_user`, `additional_notes`, C/U |
| [Dentist / dentists](/D:/ISSM/OravisionAI/backend/app/models/dentist.py) | `user_id`, `license_number`, `specialization`, `clinic_name`, `clinic_address`, `years_of_experience`, `bio`, `verification_status`, `verified_at`, `verified_by_id`, `rejection_reason`, C/U |
| [DentistVerification / dentist_verifications](/D:/ISSM/OravisionAI/backend/app/models/dentist_verification.py) | `dentist_id`, `document_type`, `document_url`, `file_name`, `file_size_bytes`, `status`, `reviewer_id`, `review_notes`, `submitted_at`, `reviewed_at` |
| [PatientDentistRelationship / patient_dentist_relationships](/D:/ISSM/OravisionAI/backend/app/models/patient_dentist_relationship.py) | `patient_id`, `dentist_id`, `status`, `established_via`, C/U |
| [Screening / screenings](/D:/ISSM/OravisionAI/backend/app/models/screening.py) | `patient_id`, `created_by_id`, `status`, `clinical_notes`, `error_message`, `is_deleted`, `deleted_at`, C/U |
| [ScreeningImage / screening_images](/D:/ISSM/OravisionAI/backend/app/models/screening_image.py) | `screening_id`, `storage_path`, `file_name`, `file_size_bytes`, `mime_type`, `image_width`, `image_height`, `image_sha256`, `is_primary`, C |
| [AIModel / ai_models](/D:/ISSM/OravisionAI/backend/app/models/ai_model.py) | `name`, `model_type`, `version`, `architecture`, `weights_path`, `input_shape`, `class_labels`, `target_layers`, `is_active`, C |
| [AIPrediction / ai_predictions](/D:/ISSM/OravisionAI/backend/app/models/ai_prediction.py) | `screening_id`, `screening_image_id`, `ai_model_id`, `predicted_class`, `confidence`, `inference_duration_ms`, `status`, `raw_output`, C |
| [PredictionProbability / prediction_probabilities](/D:/ISSM/OravisionAI/backend/app/models/prediction_probability.py) | `ai_prediction_id`, `class_name`, `probability`, `class_index` |
| [YOLODetection / yolo_detections](/D:/ISSM/OravisionAI/backend/app/models/yolo_detection.py) | `screening_id`, `screening_image_id`, `ai_model_id`, `detected_class`, `confidence`, `bbox_x_min`, `bbox_y_min`, `bbox_x_max`, `bbox_y_max`, `detection_metadata`, C |
| [XAIResult / xai_results](/D:/ISSM/OravisionAI/backend/app/models/xai_result.py) | `ai_prediction_id`, `screening_image_id`, `method`, `target_layer`, `is_primary_user_facing`, `heatmap_storage_path`, `overlay_image_storage_path`, `parameters`, C |
| [RiskAssessment / risk_assessments](/D:/ISSM/OravisionAI/backend/app/models/risk_assessment.py) | `screening_id`, `ai_prediction_id`, `risk_level`, `risk_score`, `contributing_factors`, `summary`, `recommended_action`, C |
| [DentistAssessment / dentist_assessments](/D:/ISSM/OravisionAI/backend/app/models/dentist_assessment.py) | `screening_id`, `dentist_id`, `clinical_observations`, `diagnosis_notes`, `treatment_recommendation`, `referral_needed`, `referral_specialty`, `is_finalized`, `finalized_at`, C/U |
| [Report / reports](/D:/ISSM/OravisionAI/backend/app/models/report.py) | `screening_id`, `report_number`, `generated_by_id`, `report_title`, `summary`, `report_data`, `pdf_storage_path`, C/U |
| [DentistAvailability / dentist_availabilities](/D:/ISSM/OravisionAI/backend/app/models/dentist_availability.py) | `dentist_id`, `day_of_week`, `start_time`, `end_time`, `slot_duration_minutes`, `is_active` |
| [Appointment / appointments](/D:/ISSM/OravisionAI/backend/app/models/appointment.py) | `patient_id`, `dentist_id`, `screening_id`, `scheduled_start`, `scheduled_end`, `appointment_type`, `status`, `cancellation_reason`, `cancelled_by_id`, `patient_notes`, `dentist_notes`, C/U |
| [Consultation / consultations](/D:/ISSM/OravisionAI/backend/app/models/consultation.py) | `appointment_id`, `patient_id`, `dentist_id`, `stream_call_id`, `stream_channel_id`, `consultation_type`, `session_status`, `started_at`, `ended_at`, `duration_seconds`, `clinical_summary`, C/U |
| [Conversation / conversations](/D:/ISSM/OravisionAI/backend/app/models/conversation.py) | `patient_id`, `dentist_id`, `stream_channel_id`, `conversation_type`, `is_active`, `last_message_at`, C/U |
| [Message / messages](/D:/ISSM/OravisionAI/backend/app/models/message.py) | `conversation_id`, `sender_id`, `report_id`, `stream_message_id`, `message_type`, `content`, `attachment_storage_path`, `is_read`, `read_at`, C |
| [MessageAttachment / message_attachments](/D:/ISSM/OravisionAI/backend/app/models/message_attachment.py) | `message_id`, `storage_path`, `original_filename`, `mime_type`, `file_size`, `attachment_type`, C |
| [Notification / notifications](/D:/ISSM/OravisionAI/backend/app/models/notification.py) | `user_id`, `notification_type`, `title`, `message`, `action_url`, `is_read`, `read_at`, C |
| [AuditLog / audit_logs](/D:/ISSM/OravisionAI/backend/app/models/audit_log.py) | `user_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `user_agent`, `details`, `timestamp` |

## 9.3 Relationships and cardinalities

| Relationship | Implemented cardinality |
|---|---|
| User → Patient | 1 → 0..1, unique `patients.user_id` |
| User → Dentist | 1 → 0..1, unique `dentists.user_id` |
| Patient → Medical profile | 1 → 0..1 |
| Patient ↔ Dentist | Many-to-many through `PatientDentistRelationship`; unique pair |
| Patient → Screening | 1 → many |
| Screening → Images | 1 → many |
| Screening/Image/AIModel → Predictions | Each has 1 → many predictions |
| Prediction → Class probabilities | 1 → many; service normally inserts seven |
| Screening/Image/AIModel → Detections | Each has 1 → many detections |
| Prediction → XAI results | 1 → many |
| Screening → Risk assessment | 1 → 0..1, unique screening FK |
| Screening → Report | 1 → 0..1, unique screening FK |
| Screening → Dentist assessments | 1 → many |
| Dentist → Verification submissions | 1 → many |
| Dentist → Availability windows | 1 → many |
| Patient/Dentist → Appointments | Each has 1 → many |
| Screening → Appointments | 1 → many; appointment screening link optional |
| Appointment → Consultation | 1 → 0..1, unique appointment FK |
| Patient/Dentist → Conversations | Each has 1 → many; unique pair plus conversation type |
| Conversation → Messages | 1 → many |
| User → Sent messages | 1 → many |
| Message → Attachments | 1 → many |
| Report → Shared messages | 1 → many through nullable `messages.report_id` |
| User → Notifications/Audit records | 1 → many |

Additional user references identify report generators, screening creators, verification reviewers, verifying administrators, and appointment cancellers.

## 9.4 Constraints relevant to diagrams

- Passwords and authentication tokens are not application database fields.
- Clinics are fields on `Dentist`, not a separate `Clinic` entity.
- Review requests are represented through assessment drafts.
- Referral information is stored on assessments; there is no referral-management entity.
- `DentistAssessment` lacks a database uniqueness constraint on `(screening_id, dentist_id)`, although services expect one assessment per pair.
- Images, PDFs, and heatmaps are stored as objects; PostgreSQL holds paths and metadata.
- Screening deletion is soft deletion in the normal API.
- No prescription, payment, insurance, laboratory, or hospital entity was found.

# 10. Image upload, preprocessing, prediction, and storage workflow

## 10.1 Upload validation

`StorageService.validate_image_file` checks:

- Nonempty content.
- Maximum file size: **15 MiB**.
- Allowed extensions: `.jpg`, `.jpeg`, `.png`, `.webp`.
- Allowed MIME types: JPEG, PNG, WebP.
- Matching recognized binary signature for the declared MIME.

The ASGI middleware separately limits multipart requests to **20 MiB** and ordinary/JSON bodies to **1 MiB**.

Evidence: [StorageService.validate_image_file](/D:/ISSM/OravisionAI/backend/app/services/storage_service.py), [Settings](/D:/ISSM/OravisionAI/backend/app/core/config.py), and [RequestSizeLimitMiddleware](/D:/ISSM/OravisionAI/backend/app/core/security.py).

No implemented oral-image suitability classifier, blur/lighting threshold, face detection, lesion segmentation, or automatic lesion crop was found.

## 10.2 Storage and metadata

1. Service verifies patient ownership.
2. Generates a UUID filename.
3. Computes SHA-256 and image dimensions.
4. Uploads bytes to Supabase.
5. Persists `ScreeningImage`.
6. If database persistence fails, attempts object cleanup.

Storage key:

```text
screenings/{patient_id}/{screening_id}/{uuid}.{extension}
```

Evidence: `StorageService.upload_screening_image` and [ScreeningService.attach_screening_image](/D:/ISSM/OravisionAI/backend/app/services/screening_service.py).

## 10.3 Inference

1. Fetch screening, images, and existing predictions with ownership filtering.
2. Return existing completed inference unless recomputation is requested.
3. Ensure classifier availability.
4. Find/create model registry records.
5. Download each image.
6. Run classifier.
7. Run YOLO independently on the original decoded image.
8. Persist prediction, seven probabilities, and detections.
9. Commit completed screening.
10. Attempt automatic triage and notification creation.

**The implemented pipeline does not feed YOLO crops into EfficientNet.** Both models process the image independently.

Evidence: [AIInferenceService.run_screening_inference](/D:/ISSM/OravisionAI/backend/app/services/ai_inference_service.py).

## 10.4 Explanation and report storage

```text
xai/{patient_id}/{screening_id}/{prediction_id}/{method}/...
reports/{patient_id}/{screening_id}/{report_number}.pdf
chat/{conversation_id}/{message_id}/{uuid}.{extension}
```

XAI produces heatmap and blended overlay PNGs. Reports persist a JSON snapshot and PDF path.

Clients request signed artifact URLs, normally valid for **900 seconds**, or download reports through the authenticated API.

Evidence: `StorageService.upload_xai_artifact / upload_report_pdf / upload_chat_attachment / create_signed_url` and `get_artifact_signed_url`.

## 10.5 Storage fallback behavior

When Supabase is unconfigured:

- Upload functions may return object references without storing bytes.
- Image download tries a local path.
- If absent, it returns a synthetic PNG fallback.
- Report download does not have the same synthetic fallback.
- Signed URL creation returns no URL when unconfigured.
- In development/test, a signing network exception can produce a fabricated development-token URL.

Configured Supabase upload/download network failures raise errors.

These fallback paths must be distinguished from successful real-image persistence and prediction.

Evidence: [StorageService.download_screening_image / create_signed_url / _upload_to_supabase / _download_from_supabase](/D:/ISSM/OravisionAI/backend/app/services/storage_service.py).

# 11. Exact AI models, shapes, labels, scores, and loading

## 11.1 Classifier architecture verified from artifact

Artifact: [best_7teeth_efficientnetb0_verified.keras](/D:/ISSM/OravisionAI/ai_models/best_7teeth_efficientnetb0_verified.keras).

Its internal `config.json` defines this graph:

```text
image_input: Input(None, 224, 224, 3)
  → 7teeth_augmentation: Sequential
  → efficientnetb0: Functional backbone
  → global_average_pooling: GlobalAveragePooling2D
  → image_embedding: Dense(256, ReLU)
  → image_embedding_bn: BatchNormalization
  → image_dropout: Dropout(0.4)
  → seven_class_classifier: Dense(7, Softmax)
```

The saved backbone is marked **`trainable=False`**.

### Embedded augmentation

| Layer | Saved configuration |
|---|---|
| RandomFlip | Horizontal |
| RandomRotation | Factor `[-0.08, 0.08]` |
| RandomZoom | Height/width factor `0.1` |
| RandomContrast | Factor `[0, 0.1]` |
| RandomBrightness | Factor `[-0.1, 0.1]` |

These are training augmentation layers; ordinary prediction does not intentionally run random training augmentation.

### Backbone structure

The nested EfficientNetB0 contains 238 serialized layers, including convolution, depthwise convolution, batch normalization, activations, squeeze/excitation operations, residual additions, and dropout.

| Backbone stage | Blocks | Projection/output channels |
|---|---|---|
| Stem | `stem_conv`, 3×3 stride 2 | 32 |
| Stage 1 | `block1a` | 16 |
| Stage 2 | `block2a`, `block2b` | 24 |
| Stage 3 | `block3a`, `block3b` | 40 |
| Stage 4 | `block4a`–`block4c` | 80 |
| Stage 5 | `block5a`–`block5c` | 112 |
| Stage 6 | `block6a`–`block6d` | 192 |
| Stage 7 | `block7a` | 320 |
| Top | `top_conv`, 1×1 | 1280 |

For the fixed input, the backbone’s final feature representation is consistent with `7×7×1280`, followed by global average pooling to 1280 values and the 256-unit head.

The artifact also contains internal rescaling/normalization layers. An SDS diagram should not add another arbitrary `/255` preprocessing layer outside this saved graph.

## 11.2 Classifier preprocessing and output

`preprocess_image_for_efficientnet`:

1. Decodes using Pillow.
2. Converts to RGB.
3. Resizes directly to **224×224** using bilinear interpolation.
4. Converts to `float32`.
5. Adds batch dimension.
6. Calls Keras EfficientNet `preprocess_input`, falling back to the batch array if that call fails.

Shapes:

| Stage | Shape |
|---|---|
| Source image | Variable `H×W×3` after RGB conversion |
| Classifier input | `(1, 224, 224, 3)` |
| Classifier output | `(1, 7)` |
| Persisted probabilities | Seven rows per normal prediction |

Evidence: [preprocess_image_for_efficientnet / AIInferenceService.classify_image](/D:/ISSM/OravisionAI/backend/app/services/ai_inference_service.py).

There is no explicit EXIF-orientation correction, aspect-ratio-preserving classifier resize, or lesion cropping in this preprocessing function.

## 11.3 Exact runtime class order

| Index | Code | Label |
|---|---|---|
| 0 | `CaS` | Canker Sore |
| 1 | `CoS` | Cold Sore |
| 2 | `Gum` | Gum Disease |
| 3 | `MC` | Mucocele |
| 4 | `OC` | Oral Cancer |
| 5 | `OLP` | Oral Lichen Planus |
| 6 | `OT` | Oral Thrush |

Evidence: `EFFICIENTNET_CLASS_CODES`, `EFFICIENTNET_CLASS_NAMES`.

This is the **application’s runtime mapping**. Original dataset class-index provenance cannot be independently checked without the missing training material.

There is no healthy/normal or unknown class.

## 11.4 Confidence calculation

- Predicted class: `argmax` of model output.
- Confidence: winning softmax value, clamped to `[0,1]`, rounded to four decimals.
- Each probability is similarly clamped and rounded.
- Stored as `Numeric(5,4)`.
- No application confidence-rejection threshold or probability calibration was found.

Confidence is a model class score. It is not demonstrated diagnostic accuracy or patient disease probability.

## 11.5 Detector architecture verified from checkpoint

Artifact: [oravisionai_yolo.pt](/D:/ISSM/OravisionAI/ai_models/oravisionai_yolo.pt).

Checkpoint metadata identifies:

- `DetectionModel`
- Architecture YAML: **`yolo11n.yaml`**
- Scale: **`n`**
- Input channels: **3**
- Classes: **1**
- Names: **`{0: 'item'}`**

The 24 top-level modules are:

```text
0 Conv
1 Conv
2 C3k2
3 Conv
4 C3k2
5 Conv
6 C3k2
7 Conv
8 C3k2
9 SPPF
10 C2PSA
11 Upsample
12 Concat [11, 6]
13 C3k2
14 Upsample
15 Concat [14, 4]
16 C3k2
17 Conv
18 Concat [17, 13]
19 C3k2
20 Conv
21 Concat [20, 10]
22 C3k2
23 Detect [16, 19, 22]
```

Thus the detector should be represented as a one-class YOLO11n localization model, rather than a seven-disease detector.

**Mismatch:** `run_screening_inference` registers detector labels `["Lesion", "Abnormality"]`, but actual detection labels come from checkpoint `results.names`, which contains `item`.

## 11.6 Detector preprocessing and output

Application code:

```text
bytes → Pillow RGB → YOLO model call → boxes/classes/confidences
```

Installed Ultralytics source performs letterboxing, BCHW conversion, RGB handling, floating-point conversion, and division by 255.

The checkpoint retains `imgsz=416`; installed `_reset_ckpt_args` preserves `imgsz`. Prediction uses rectangular letterboxing, so the effective tensor is **`(1,3,H',W')`**, not necessarily exactly `(1,3,416,416)` for every aspect ratio.

The installed prediction default confidence threshold is **0.25**; application code does not override it. Installed default NMS IoU is **0.7**.

Application output per detection:

```text
class_name
confidence
bbox: x_min, y_min, x_max, y_max
```

Coordinates are normalized against original width/height, clamped to `[0,1]`, and rounded to four decimals.

Raw detector-head tensor dimensions were not executed/measured; the API exposes a variable-length list of detections.

Evidence: [AIInferenceService.detect_lesions](/D:/ISSM/OravisionAI/backend/app/services/ai_inference_service.py), installed [Model.predict / _reset_ckpt_args](/D:/ISSM/OravisionAI/backend/venv/Lib/site-packages/ultralytics/engine/model.py), and [BasePredictor.preprocess / pre_transform](/D:/ISSM/OravisionAI/backend/venv/Lib/site-packages/ultralytics/engine/predictor.py).

## 11.7 Loading process

`AIModelManager` lazily loads and caches models per process:

- Classifier: `tf.keras.models.load_model(path, compile=False)`
- Detector: `YOLO(path)`

Local backend environment paths point to `../ai_models/...`, resolving correctly when launched from `backend/`.

Missing classifier prevents real classification. Missing detector returns an empty detection list. A failed lazy-load attempt is remembered, so later getter calls do not automatically retry.

Evidence: [AIModelManager](/D:/ISSM/OravisionAI/backend/app/services/ai_inference_service.py), [Settings](/D:/ISSM/OravisionAI/backend/app/core/config.py).

## 11.8 XAI implementation and limitations

| Method | Role/default |
|---|---|
| Occlusion Sensitivity | Primary |
| Grad-CAM | Primary |
| Grad-CAM++ | Secondary |
| LayerCAM | Secondary |
| Score-CAM | Secondary |
| Integrated Gradients | Secondary |

Defaults: occlusion patch 32, stride 16; integrated gradients 25 steps; Score-CAM maximum 16 channels; preferred target `block6a_expand_conv`.

Evidence: [XAIAlgorithms / XAIService](/D:/ISSM/OravisionAI/backend/app/services/xai_service.py).

Important limitations:

1. **Nested-backbone lookup:** `find_target_conv_layer` examines top-level layers, while the saved convolution layers are inside nested `efficientnetb0`. The named target is not a top-level layer. This is a static compatibility concern for CAM methods; successful real-model CAM execution was not established.
2. **Grad-CAM++ implementation:** the function uses normalized positive first-order gradients. The source does not implement the higher-order derivative formulation claimed by its description.
3. **Synthetic fallbacks:** algorithms return synthetic maps when `model is None`; the service can call these paths for existing predictions.
4. **Failure isolation:** each method catches failures and continues, so successful endpoint completion does not prove every requested explanation was generated.

# 12. Training, validation, and testing code

## 12.1 Training implementation

**NOT FOUND:** standalone training scripts, training notebooks, dataset manifests, original labels/annotations, split-generation code, or a reproducible training environment.

Available artifacts contain useful metadata, but do not replace the training pipeline.

### Classifier artifact metadata

- Saved with Keras **3.13.2**.
- Save timestamp: **2026-08-18**.
- Adam learning rate approximately `0.001`.
- Sparse categorical cross-entropy, `from_logits=False`.
- Sparse categorical accuracy metric.
- Frozen saved backbone.
- Embedded augmentation configuration described above.

No classifier confusion matrix, held-out accuracy, sensitivity, specificity, or per-class evaluation dataset was found.

### Detector artifact metadata

- Saved Ultralytics version **8.4.130**.
- Save timestamp: **2026-08-27**.
- Base model `yolo11n.pt`.
- Requested epochs: **20**; embedded history contains 20 epochs.
- Batch size **2**.
- Image size **416**.
- CPU training configuration.
- Seed **42**.
- Patience **5**.
- Single-class mode enabled.

Embedded `train_metrics`:

| Metric | Stored value |
|---|---|
| Precision | 0.32773 |
| Recall | 0.31142 |
| mAP50 | 0.24405 |
| mAP50–95 | 0.11823 |

These are checkpoint metadata, **not independently reproduced test results**. The final history row differs from the stored `train_metrics`; they should not be conflated.

## 12.2 Backend tests

Accessible formal tests cover:

- Development CORS acceptance/rejection.
- Screening ownership.
- Worker cancellation and late-start prevention.
- Worker capacity/crash handling.
- Preservation of successful outputs when optional stages fail.
- Storage network failure behavior.
- Transmission of actual upload bytes.

Evidence: [test_development_cors.py](/D:/ISSM/OravisionAI/backend/tests/test_development_cors.py), [test_screening_workflow.py](/D:/ISSM/OravisionAI/backend/tests/test_screening_workflow.py), [test_storage_network_failure.py](/D:/ISSM/OravisionAI/backend/tests/test_storage_network_failure.py).

These use mocks and test doubles; they do not establish real model accuracy.

## 12.3 Mobile tests

Test files cover HTTP/API behavior, API addressing, availability helpers, consultation actions, media errors, native-call startup, image uploads, and screening cancellation.

Evidence: [mobile/tests](/D:/ISSM/OravisionAI/mobile/tests) and [verify-preview.mjs](/D:/ISSM/OravisionAI/mobile/scripts/verify-preview.mjs).

The browser preview verification uses synthetic Firebase/API responses according to its project documentation.

## 12.4 Historical validation and demo evidence

`scratch/` contains extensive phase-specific validation scripts, but some:

- Use mocks/synthetic inputs.
- Assume the former developer’s absolute paths.
- Assert the former 23-table count.
- Exercise services or external systems if executed.

`brag-output/` contains isolated promotional/demo code. Its claims audit explicitly distinguishes seeded demonstrations from live backend inference.

Evidence: [validate_phase9b.py](/D:/ISSM/OravisionAI/scratch/validate_phase9b.py), [claims-audit.md](/D:/ISSM/OravisionAI/brag-output/claims-audit.md), and [handoff.md](/D:/ISSM/OravisionAI/handoff.md).

**No tests were run during this read-only analysis.**

# 13. External integrations and services

| Integration | Actual role and status |
|---|---|
| Firebase Authentication | IMPLEMENTED: email/password identities and client sessions |
| Firebase Admin | IMPLEMENTED: server token verification |
| Supabase Storage | IMPLEMENTED: screening images, explanations, PDFs, chat attachments |
| Stream Video/Audio | IMPLEMENTED: token generation, basic user synchronization, client media calls |
| Stream Chat | PLANNED: identifiers reserved; actual messages use PostgreSQL/REST |
| Expo/EAS | PARTIALLY IMPLEMENTED deployment configuration; build/submission success not verified |
| Local PostgreSQL | Configured; Docker hosting described in mobile README |
| Email/SMS/push providers | PLANNED; no active integration found |

Evidence: [firebase.py](/D:/ISSM/OravisionAI/backend/app/core/firebase.py), [StorageService](/D:/ISSM/OravisionAI/backend/app/services/storage_service.py), [StreamService](/D:/ISSM/OravisionAI/backend/app/services/stream_service.py), [ConversationService](/D:/ISSM/OravisionAI/backend/app/services/conversation_service.py), and [eas.json](/D:/ISSM/OravisionAI/mobile/eas.json).

Text messaging is not currently sent through Stream merely because database fields are named `stream_channel_id` and `stream_message_id`.

# 14. Authentication, authorization, security, and logging

## 14.1 Implemented controls

- Firebase bearer-token verification.
- Database-backed account role and activation state.
- Ownership, participation, and relationship checks.
- Pydantic validation and forbidden extra fields on several request schemas.
- UUID-based storage keys.
- Upload size, extension, MIME, and signature checks.
- Artifact paths checked against records belonging to the requested screening.
- Signed artifact URLs.
- Process-local rate limiting with HTTP 429 and `Retry-After`.
- Request-body size enforcement.
- Defensive API headers and conditional HSTS.
- Sanitized exception responses.
- Audit records for many administrative and clinical actions.
- Sensitive-key redaction when returning audit details.
- Model catalog excludes internal weight paths.

Evidence: [auth.py](/D:/ISSM/OravisionAI/backend/app/core/auth.py), [security.py](/D:/ISSM/OravisionAI/backend/app/core/security.py), [exceptions.py](/D:/ISSM/OravisionAI/backend/app/core/exceptions.py), `get_artifact_signed_url`, and `AdminAnalyticsService._redact_details`.

Configured rate categories:

| Category | Limit per 60 seconds |
|---|---|
| `ai_run` | 10 |
| `image_upload` | 20 |
| `report_ops` | 15 |
| `identity_read` | 60 |
| Default | 120 |

Enforcement is explicitly invoked by routes; this is not evidence that every endpoint has a universal rate limit.

## 14.2 Important limitations

- Firebase verification uses **`check_revoked=False`**.
- `is_email_verified` is synchronized but is not a general authorization prerequisite.
- Admin is blocked from public registration, but the onboarding role transition is an implemented exception to permanent role immutability.
- Report/risk dentist authorization is less restrictive than screening-review authorization.
- Audit records are described as immutable, but no database immutability trigger was found.
- No complete application MFA, account recovery, retention/purge, consent-revocation interface, or malware-scanning pipeline was found.
- Signing fallback behavior and synthetic-image fallback weaken the interpretation of development results.
- Stream tokens are user tokens; source does not establish call-scoped provider permissions or server-configured room membership.
- SQL query echo follows `settings.debug`; operational logging should not be described as universally PHI-redacted.

Evidence: `verify_firebase_id_token`, `get_current_active_user`, report/risk access helpers, [AuditLog](/D:/ISSM/OravisionAI/backend/app/models/audit_log.py), and `get_engine`.

## 14.3 Logging and notifications

`setup_logging` sends formatted logs to stdout and lowers Uvicorn access/HTTPX logging verbosity. No dedicated centralized log collector, file rotation, tracing service, or SIEM integration was found.

Notification delivery is database-based. Web defaults to polling messages around 15 seconds and notifications around 60 seconds.

`NotificationService.create_notification` flushes but does not commit; transaction completion belongs to callers. Inference’s completion notification is created after prior commits without an evident subsequent commit in that method, so durable delivery should not be assumed for that path.

Evidence: [setup_logging](/D:/ISSM/OravisionAI/backend/app/core/logging.py), [useConversations](/D:/ISSM/OravisionAI/frontend/src/hooks/useConversations.ts), [useNotifications](/D:/ISSM/OravisionAI/frontend/src/hooks/useNotifications.ts), and `AIInferenceService.run_screening_inference`.

# 15. Deployment architecture and configuration

## 15.1 Evidenced local configuration

```text
React web client — HTTP API → FastAPI/Uvicorn
Expo mobile client — HTTP API → same FastAPI/Uvicorn

FastAPI → local PostgreSQL
FastAPI → Firebase authentication verification
FastAPI → Supabase object storage
FastAPI → local TensorFlow/Ultralytics model artifacts
FastAPI → Stream token/user APIs

Web/mobile clients → Stream live media
```

Observed configuration:

- Web development/preview port: **5173**.
- Web API target: local HTTP backend on **8000**.
- Mobile API target: LAN HTTP backend on **8000**.
- Local database port: **5433**.
- Backend environment: **development**.
- Model paths: relative references from backend to root `ai_models/`.
- Mobile address resolver supports LAN, emulator, browser loopback, and explicit overrides.

Evidence: [vite.config.ts](/D:/ISSM/OravisionAI/frontend/vite.config.ts), [env.ts](/D:/ISSM/OravisionAI/frontend/src/config/env.ts), [resolveApiAddress](/D:/ISSM/OravisionAI/mobile/src/config/apiAddress.ts), and backend settings/environment configuration.

The mobile README describes a Docker container named `oravisionai-postgres-dev`. Its current runtime existence was not verified.

## 15.2 Worker deployment constraint

`WorkflowRegistry`:

- Is held in API-process memory.
- Uses spawned child processes.
- Allows at most two simultaneously running screening workflows.
- Keeps temporary in-memory job history.
- Does not implement a durable shared queue.

The project explicitly documents a **single Uvicorn API worker** requirement for this workflow. Multiple API workers would not share job ownership or cancellation state.

Evidence: [WorkflowRegistry](/D:/ISSM/OravisionAI/backend/app/services/screening_workflow.py) and [mobile README](/D:/ISSM/OravisionAI/mobile/README.md).

## 15.3 Mobile deployment

- EAS development, preview, and production profiles exist.
- Preview Android profile produces an APK.
- Distribution configuration requires an HTTPS backend URL.
- Native calls require a development/native build; Expo Go displays an explanatory fallback.
- Android source exists; an iOS native project was not found.
- App identifiers use `com.oravisionai.mobile`.

Evidence: [app.config.ts](/D:/ISSM/OravisionAI/mobile/app.config.ts), [app.json](/D:/ISSM/OravisionAI/mobile/app.json), and [LiveCall.native](/D:/ISSM/OravisionAI/mobile/src/components/LiveCall.native.tsx).

Checked-in Android caveats:

- Manifest contains `RECORD_AUDIO` with `tools:node="remove"`.
- Manifest permits cleartext traffic.
- Local release build configuration uses debug signing.
- Manifest disables Expo Updates.

These describe checked-in native configuration, not necessarily a future regenerated/EAS artifact.

Evidence: [AndroidManifest.xml](/D:/ISSM/OravisionAI/mobile/android/app/src/main/AndroidManifest.xml) and [app/build.gradle](/D:/ISSM/OravisionAI/mobile/android/app/build.gradle).

## 15.4 Production configuration not found

No application Dockerfile, Compose file, reverse-proxy configuration, Kubernetes manifests, infrastructure-as-code, CI/CD workflow, production domain/TLS setup, or automated backup configuration was located.

`/health` returns a static healthy response; it does not verify database, model, Firebase, storage, or Stream readiness.

Therefore the evidenced deployment is a locally configured application with external services and mobile build profiles—not a verified production deployment.

# 16. Relationships and interactions between major components

## 16.1 Component boundaries for architecture diagrams

| Component | Calls/interacts with | Responsibility |
|---|---|---|
| React web UI | Firebase SDK, API client, Stream SDK | User interaction, role navigation, results and clinical interfaces |
| Expo mobile UI | Firebase SDK, API client, native device APIs, Stream SDK | Shared-account patient/dentist mobile workflows |
| API clients | FastAPI | Bearer-token injection, JSON/multipart requests, downloads, errors |
| Firebase Admin adapter | Firebase verification infrastructure | Validate identity |
| User service | PostgreSQL | Map Firebase identity to application accounts/profiles |
| Screening service | PostgreSQL, storage adapter | Screening lifecycle and image metadata |
| Workflow registry | Child worker, progress queue | Start, track, cancel screening jobs |
| AI inference service | Storage, model manager, PostgreSQL | Classification, detection, persistence |
| XAI service | Classifier, storage, PostgreSQL | Attribution maps and overlays |
| Risk service | Predictions, patient/profile context, PostgreSQL | Deterministic triage |
| Report service | Screening graph, renderer, storage, PostgreSQL | Snapshot and PDF lifecycle |
| Clinical assessment service | Screening graph, relationships, appointments, PostgreSQL | Professional review and authorization |
| Appointment service | Availability, relationships, notifications, PostgreSQL | Booking and lifecycle |
| Consultation service | Appointments, Stream adapter, PostgreSQL | Clinical session lifecycle and token issuance |
| Conversation service | PostgreSQL, storage, report service | Messages, attachments, report sharing |
| Notification service | PostgreSQL | In-app alerts and read states |
| Admin services | PostgreSQL | Verification, status management, audit, aggregates |

Mobile also directly imports shared TypeScript contracts from `frontend/src/types`. Metro watches that directory. This is a **build-time source dependency**, separate from runtime API communication.

Evidence: [mobile/src/types/index.ts](/D:/ISSM/OravisionAI/mobile/src/types/index.ts) and [metro.config.js](/D:/ISSM/OravisionAI/mobile/metro.config.js).

## 16.2 Triage engine interaction

The triage engine is deterministic application logic, not a third trained neural model.

Priority rules:

1. Oral Cancer classification → `critical`.
2. Oral Lichen Planus or multiple documented current exposures → `high`.
3. Gum Disease, Oral Thrush, betel use, regular/heavy smoking, or frequent alcohol use → `moderate`.
4. Age ≥50 with a classification present, absent higher-priority rules → `moderate`.
5. Otherwise → `low`.

YOLO detections are recorded as localization context and do not independently escalate the tier.

Stored scores `25/50/75/100` are technical ordinal indexes, not calculated cancer probabilities.

Evidence: [RiskAssessmentService.evaluate_clinical_context / TIER_TECHNICAL_INDEX](/D:/ISSM/OravisionAI/backend/app/services/risk_assessment_service.py).

## 16.3 Documentation-critical discrepancies and limitations

| Finding | Consequence for SRS/SDS |
|---|---|
| README says Firebase Storage; code uses Supabase | Draw Supabase as the object store |
| Documentation says 23 entities; current ORM has 24 | Include `MessageAttachment` |
| Detector registry labels differ from checkpoint | Document actual single detector class `item` and the mismatch |
| Google login appears only as intent | Do not mark Google login implemented |
| Stream-named chat identifiers are local strings | Draw REST/PostgreSQL messaging separately from Stream media |
| Web and mobile screening orchestration differ | Use separate sequence variants |
| Review request creates assessment draft | Do not invent a review-request table |
| CAM lookup does not traverse nested backbone | Mark real-model CAM compatibility unresolved |
| Grad-CAM++ code differs from its description | Do not claim exact research-method equivalence |
| Storage/XAI synthetic fallbacks exist | Separate development fallback from real prediction evidence |
| Report snapshot is cached | Later dentist assessments require regeneration to enter an existing report |
| Report/triage select `ai_predictions[0]` | Do not claim defined multi-image aggregation or highest-risk selection |
| Forced inference appends prediction rows | Do not assume replacement/version-selection semantics |
| Appointment overlap checks use queries/row locks without an exclusion constraint | Do not claim proven concurrency-safe double-booking prevention |
| `request_screening_review` references `HTTPException` and `status` without importing them in its service module | Certain validation/error branches can fail unexpectedly |
| Android manifest removes microphone permission | Native audio/video readiness remains unresolved |
| Audit “immutability” is service intent | Do not depict database-enforced append-only storage |
| Training source/datasets are absent | Do not claim reproducible training or verified held-out performance |
| Demo assets contain seeded/synthetic results | Do not use promotional output as live integration evidence |

Evidence for the remaining items: `ReportService.generate_screening_report / build_report_snapshot`, `RiskAssessmentService.assess_screening`, `AIInferenceService.run_screening_inference`, `AppointmentService.create_appointment`, and `DentistAssessmentService.request_screening_review`.

For subsequent diagrams, the defensible system boundary is **two clients sharing one modular FastAPI backend, PostgreSQL, Supabase object storage, Firebase identity, local classifier/detector execution, and Stream live media**, with the limitations above explicitly retained.
