# OraVisionAI API. Build from the repository root:
#   docker build -f backend/Dockerfile -t oravisionai-api .
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TF_CPP_MIN_LOG_LEVEL=2

# Libraries that OpenCV (pulled in by ultralytics) loads when it starts.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# PyTorch for CPU only. The default Linux wheel bundles GPU libraries that add several GB.
RUN pip install "torch>=2.7.0" "torchvision>=0.22.0" --index-url https://download.pytorch.org/whl/cpu

WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/app app
COPY backend/alembic alembic
COPY backend/alembic.ini .
COPY backend/scripts scripts
# Keep the large ViT-Large checkpoint on the host (fetched with Git LFS) and
# mount it into the container at runtime. Only the legacy model artifacts are
# baked into the image.
COPY ai_models/best_7teeth_efficientnetb0_verified.keras /srv/ai_models/best_7teeth_efficientnetb0_verified.keras
COPY ai_models/oravisionai_yolo.pt /srv/ai_models/oravisionai_yolo.pt

RUN useradd --create-home appuser && chown -R appuser /srv
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)"

# One worker only: screening progress and rate limits are kept in this process's memory.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]
