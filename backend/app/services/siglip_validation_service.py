"""SigLIP 2 zero-shot validation for uploaded intraoral photographs.

The validator is intentionally separate from both diagnostic models. It uses
Google's public pretrained ``google/siglip2-base-patch16-224`` checkpoint with
the official Transformers processor, in evaluation/inference mode only.
"""

from __future__ import annotations

from dataclasses import dataclass
import io
import logging
from pathlib import Path
from typing import Any, Literal, Optional, Tuple

import numpy as np
from PIL import Image

from app.core.config import get_settings

logger = logging.getLogger(__name__)

ValidationStatus = Literal["accepted", "rejected", "uncertain"]

VALIDATION_LABELS: Tuple[str, ...] = (
    "A photograph showing the human mouth or oral region, including lips, "
    "teeth, gums, tongue, or oral tissues.",

    "A photograph of a beverage bottle or container.",
    "A photograph of food.",
    "A photograph of a human face or portrait.",
    "A photograph of an outdoor landscape.",
    "A photograph of an unrelated everyday object.",
    "A photograph of a dental model or artificial teeth.",
    "A medical illustration or anatomical diagram.",
    "A screenshot or document."
)


@dataclass(frozen=True)
class ImageValidationResult:
    status: ValidationStatus
    message: str
    top_label: str
    top_score: float
    margin: float


class SigLIP2ImageValidator:
    """Cached singleton for local SigLIP 2 image-text inference."""

    _model: Optional[Any] = None
    _processor: Optional[Any] = None
    _device: Optional[Any] = None
    _load_attempted = False

    @classmethod
    def load(cls) -> Optional[Any]:
        if cls._model is not None and cls._processor is not None:
            return cls._model
        if cls._load_attempted:
            return None

        cls._load_attempted = True
        settings = get_settings()
        try:
            import torch
            from transformers import AutoModel, AutoProcessor

            cache_dir = Path(settings.siglip_model_cache_dir)
            cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info("Loading pretrained SigLIP 2 validator from %s", settings.siglip_model_repo)
            processor = AutoProcessor.from_pretrained(
                settings.siglip_model_repo,
                cache_dir=str(cache_dir),
            )
            model = AutoModel.from_pretrained(
                settings.siglip_model_repo,
                cache_dir=str(cache_dir),
            )
            if settings.siglip_device == "cuda" and not torch.cuda.is_available():
                raise RuntimeError("SIGLIP_DEVICE=cuda was requested, but CUDA is unavailable.")
            use_cuda = settings.siglip_device == "cuda" or (
                settings.siglip_device == "auto" and torch.cuda.is_available()
            )
            device = torch.device("cuda" if use_cuda else "cpu")
            cls._processor = processor
            cls._model = model.to(device).eval()
            cls._device = device
            logger.info("SigLIP 2 validator loaded successfully on %s", device)
            return cls._model
        except Exception as exc:
            logger.error("Unable to load SigLIP 2 image validator: %s", exc)
            return None

    @classmethod
    def is_available(cls) -> bool:
        return cls.load() is not None

    @classmethod
    def validate(cls, image_bytes: bytes) -> ImageValidationResult:
        """Classify the image against nine descriptions and apply rejection logic."""
        model = cls.load()
        if model is None or cls._processor is None or cls._device is None:
            raise RuntimeError(
                "The image verification model is unavailable. Please try again shortly."
            )

        import torch

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        inputs = cls._processor(
            text=list(VALIDATION_LABELS),
            images=image,
            padding="max_length",
            return_tensors="pt",
        )
        inputs = {key: value.to(cls._device) for key, value in inputs.items() if hasattr(value, "to")}
        with torch.inference_mode():
            output = model(**inputs)
            logits = output.logits_per_image[0]

        # SigLIP logits/scores are useful for ranking, but are not calibrated
        # probabilities. Softmax is used only to normalize the nine candidate
        # scores for comparison and thresholding; it is never presented as a
        # probability to the user.
        scores = torch.softmax(logits, dim=0).detach().cpu().numpy().astype(np.float64)
        order = np.argsort(scores)[::-1]
        top_index = int(order[0])
        second_index = int(order[1])
        top_score = float(scores[top_index])
        margin = top_score - float(scores[second_index])
        settings = get_settings()
        confident = (
            top_score >= settings.siglip_acceptance_threshold
            and margin >= settings.siglip_min_margin
        )

        if top_index == 0 and confident:
            status: ValidationStatus = "accepted"
            message = "Image verified as a valid intraoral/dental photograph."
        elif top_index != 0 and confident:
            status = "rejected"
            message = "Invalid Image: Please upload a valid intraoral/dental photograph."
        else:
            status = "uncertain"
            message = "Unable to verify this image. Please upload a clearer intraoral photograph."

        return ImageValidationResult(
            status=status,
            message=message,
            top_label=VALIDATION_LABELS[top_index],
            top_score=round(top_score, 6),
            margin=round(margin, 6),
        )

