# OraVisionAI

OraVisionAI is an AI-assisted oral health screening and teleconsultation platform.

## Core Components

- Patient portal
- Dentist portal
- Administrator portal
- AI-based oral condition classification
- YOLO-based lesion detection
- Explainable AI (XAI)
- Medical screening history
- AI-generated reports
- Dentist assessment
- Dentist-patient communication
- Appointment management
- Teleconsultation
- Authentication and authorization

## Technology

### Frontend
- React
- Modern responsive UI
- Framer Motion
- Professional medical/dental visual design

### Backend
- FastAPI
- Python
- REST APIs

### Database
- PostgreSQL

### Authentication
- Firebase Authentication
- Email/password authentication
- Google authentication

### Storage
- Firebase Storage

### AI
- OraVisionAI trained YOLO model
- Verified EfficientNetB0 classification model
- Finalized XAI pipeline

### Communication
- Stream-based messaging/video consultation

## Development Status

Planning and AI experimentation completed.

Application implementation: IN PROGRESS.

## Pretrained healthy/unhealthy screening gate

Every uploaded oral image is first assessed by the official pretrained
four-class Fertroll10 model. It aggregates `healthy` against the sum of
`benign_lesion`, `cancer`, and `opmd`; only a confident unhealthy result is
sent to the existing seven-class classifier. Neither model is trained or
fine-tuned by this application.

Before running the backend, accept the conditions for
[`Fertroll10/oral-lesions-multisource-classification`](https://huggingface.co/Fertroll10/oral-lesions-multisource-classification)
with a Hugging Face account and export a token that can read the gated model:

```powershell
$env:HUGGINGFACE_TOKEN = "hf_..."
cd backend
alembic upgrade head
uvicorn app.main:app --reload
```

At startup, the provisioned `ai_models/screening_model/` ViT-Large checkpoint is
loaded directly when present; otherwise the configured official checkpoint is
downloaded once to `ai_models/huggingface` (or `/srv/ai_models/huggingface` in
Docker) and then kept in memory. Adjust `SCREENING_DECISION_THRESHOLD` (default
`0.85`) and `SCREENING_MIN_MARGIN` (default `0.15`) after validating against
your own dataset. The model folder can also be selected with
`SCREENING_MODEL_FOLDER`.
