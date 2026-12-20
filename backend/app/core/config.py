"""
OraVisionAI — Centralized Application Configuration

Loads settings from environment variables / .env file using Pydantic Settings.
All secrets remain external to source code.
"""

from functools import lru_cache
from typing import List

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide settings loaded from environment variables."""

    # --- Application ----------------------------------------------------------

    app_name: str = "OraVisionAI"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    docs_enabled: bool = True
    hsts_enabled: bool = False

    # --- Database -------------------------------------------------------------

    database_url: str = ""

    # --- Firebase Authentication ----------------------------------------------

    firebase_project_id: str = ""
    firebase_client_email: str = ""
    firebase_private_key: str = ""
    firebase_storage_bucket: str = ""  # Deprecated: replaced by Supabase Storage

    # --- Supabase Storage -----------------------------------------------------

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "oravisionai"

    # --- Screening & Uploads --------------------------------------------------

    max_upload_size_bytes: int = 15 * 1024 * 1024  # 15 MB raw file limit
    max_multipart_body_size_bytes: int = 20 * 1024 * 1024  # 20 MB multipart HTTP request limit
    max_json_body_size_bytes: int = 1 * 1024 * 1024  # 1 MB JSON HTTP request limit
    allowed_image_mime_types: List[str] = [
        "image/jpeg",
        "image/png",
        "image/webp",
    ]
    allowed_image_extensions: List[str] = [
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
    ]

    # --- Security & Rate Limiting ---------------------------------------------

    rate_limit_enabled: bool = True

    # --- AI Models ------------------------------------------------------------

    ai_model_dir: str = "ai_models"
    classifier_model_path: str = "ai_models/best_7teeth_efficientnetb0_verified.keras"
    yolo_model_path: str = "ai_models/oravisionai_yolo.pt"
    classifier_model_name: str = "OravisionAI_7Teeth_EfficientNetB0"
    classifier_model_version: str = "v1.0"
    classifier_input_shape: str = "224x224x3"
    yolo_model_name: str = "OravisionAI_YOLO"
    yolo_model_version: str = "v1.0"

    # Official pretrained four-class gate. The Hugging Face repository is
    # gated, so HUGGINGFACE_TOKEN must belong to an account that accepted its
    # terms before application startup can download the checkpoint.
    screening_gate_enabled: bool = True
    screening_model_repo: str = "Fertroll10/oral-lesions-multisource-classification"
    screening_model_folder: str = "ViT-Large/pooled"
    screening_model_local_dir: str = "ai_models/screening_model"
    screening_model_cache_dir: str = "ai_models/huggingface"
    screening_model_name: str = "Fertroll10_OralLesion_EfficientNetB3"
    screening_model_version: str = "pooled"
    huggingface_token: SecretStr = SecretStr("")
    screening_device: str = "auto"  # auto, cuda, cpu
    screening_decision_threshold: float = Field(0.70, ge=0.5, le=1.0)
    screening_min_margin: float = Field(0.10, ge=0.0, le=1.0)

    # SigLIP 2 zero-shot validation of uploaded images. These are relative
    # similarity scores, not calibrated probabilities.
    siglip_model_repo: str = "google/siglip2-base-patch16-224"
    siglip_model_cache_dir: str = "ai_models/huggingface"
    siglip_device: str = "auto"  # auto, cuda, cpu
    siglip_acceptance_threshold: float = Field(0.55, ge=0.0, le=1.0)
    siglip_min_margin: float = Field(0.10, ge=0.0, le=1.0)

    # --- Explainable AI (XAI) -------------------------------------------------

    xai_occlusion_patch_size: int = 32
    xai_occlusion_stride: int = 16
    xai_ig_steps: int = 25
    xai_scorecam_top_channels: int = 16
    xai_default_target_layer: str = "block6a_expand_conv"
    xai_generate_secondary_by_default: bool = False

    # --- Risk Assessment & Clinical Context Engine -----------------------------

    risk_engine_version: str = "v1.0"

    # --- AI Summaries (language models, tried in this order) -------------------

    groq_api_key: SecretStr = SecretStr("")
    mistral_api_key: SecretStr = SecretStr("")
    llm_groq_model: str = "openai/gpt-oss-120b"
    llm_mistral_model: str = "mistral-small-latest"
    llm_groq_backup_model: str = "openai/gpt-oss-20b"  # empty to disable
    llm_timeout_seconds: float = 60.0

    # --- Email / OTP Verification (SMTP) --------------------------------------

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    otp_expiry_seconds: int = 600
    otp_resend_cooldown_seconds: int = 45
    otp_max_attempts: int = 5
    password_reset_token_expiry_seconds: int = 600

    # --- Stream ---------------------------------------------------------------

    stream_api_key: str = ""
    stream_api_secret: str = ""

    # --- CORS -----------------------------------------------------------------

    frontend_url: str = "http://localhost:5173"
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ]

    # --- Pydantic Settings Config ---------------------------------------------

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (singleton)."""
    return Settings()
