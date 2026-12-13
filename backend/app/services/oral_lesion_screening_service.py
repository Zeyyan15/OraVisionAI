"""Pretrained four-class oral-lesion screening model.

This module deliberately owns the Hugging Face model separately from the
existing Keras seven-class classifier.  It never trains or fine-tunes the
checkpoint: the exact ``state_dict`` published by Fertroll10 is loaded with
``strict=True`` and is used only in ``eval`` mode.
"""

from __future__ import annotations

from dataclasses import dataclass
import io
import json
import logging
from pathlib import Path
from typing import Any, Dict, Literal, Optional, Tuple

import numpy as np
from PIL import Image

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SCREENING_CLASS_ORDER: Tuple[str, ...] = (
    "benign_lesion",
    "cancer",
    "healthy",
    "opmd",
)
IMAGENET_MEAN: Tuple[float, float, float] = (0.485, 0.456, 0.406)
IMAGENET_STD: Tuple[float, float, float] = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class ScreeningResult:
    """The binary decision derived from the official four-class output."""

    decision: Literal["healthy", "unhealthy", "uncertain"]
    confidence: float
    healthy_probability: float
    unhealthy_probability: float
    probabilities: Dict[str, float]


class OralLesionScreeningModel:
    """Singleton lifecycle for the official Fertroll10 pretrained checkpoint."""

    _model: Optional[Any] = None
    _config: Optional[Dict[str, Any]] = None
    _device: Optional[Any] = None
    _load_attempted = False
    _weights_path: Optional[str] = None

    @classmethod
    def load(cls) -> Optional[Any]:
        """Download once (if needed) and load the official checkpoint once."""
        if cls._model is not None:
            return cls._model
        if cls._load_attempted:
            return None

        cls._load_attempted = True
        settings = get_settings()
        try:
            import torch
            from huggingface_hub import hf_hub_download
            from safetensors.torch import load_file

            model_folder = settings.screening_model_folder.strip("/")
            if not model_folder:
                raise RuntimeError("SCREENING_MODEL_FOLDER must identify an official checkpoint folder.")

            # Prefer the explicitly provisioned local official artifacts. This
            # makes Docker/offline deployments deterministic and avoids an
            # unnecessary gated-repository request when the files already exist.
            local_dir = Path(settings.screening_model_local_dir)
            local_config = local_dir / "config.json"
            local_weights = local_dir / "model.safetensors"
            if local_config.is_file() and local_weights.is_file():
                config_path = str(local_config)
                weights_path = str(local_weights)
                logger.info("Using local official screening artifacts from %s", local_dir)
            else:
                cache_dir = Path(settings.screening_model_cache_dir)
                cache_dir.mkdir(parents=True, exist_ok=True)
                token = settings.huggingface_token.get_secret_value() or None
                config_path = hf_hub_download(
                    repo_id=settings.screening_model_repo,
                    filename=f"{model_folder}/config.json",
                    cache_dir=str(cache_dir),
                    token=token,
                )
                weights_path = hf_hub_download(
                    repo_id=settings.screening_model_repo,
                    filename=f"{model_folder}/model.safetensors",
                    cache_dir=str(cache_dir),
                    token=token,
                )
            with open(config_path, "r", encoding="utf-8") as config_file:
                config = json.load(config_file)

            model = cls._build_official_architecture(config)
            # safetensors only loads tensors.  strict=True proves this is the
            # released checkpoint for the exact architecture in config.json.
            model.load_state_dict(load_file(weights_path), strict=True)

            use_cuda = settings.screening_device == "cuda" or (
                settings.screening_device == "auto" and torch.cuda.is_available()
            )
            if settings.screening_device == "cuda" and not torch.cuda.is_available():
                raise RuntimeError("SCREENING_DEVICE=cuda was requested, but CUDA is unavailable.")
            device = torch.device("cuda" if use_cuda else "cpu")
            cls._model = model.to(device).eval()
            cls._config = config
            cls._device = device
            cls._weights_path = weights_path
            logger.info(
                "Loaded official oral-lesion screening checkpoint %s/%s on %s.",
                settings.screening_model_repo,
                model_folder,
                device,
            )
            return cls._model
        except Exception as exc:
            # A failed or gated model must never silently fall back to the
            # disease classifier: that would bypass the required screening.
            logger.error("Unable to load pretrained oral-lesion screening model: %s", exc)
            return None

    @staticmethod
    def _build_official_architecture(config: Dict[str, Any]) -> Any:
        """Instantiate the architectures in the publisher's ``src/models.py``."""
        import torch.nn as nn

        model_type = config.get("model_type")
        if model_type == "effnet":
            import geffnet

            backbone = config["enet_backbone"]

            class OfficialEfficientNet(nn.Module):
                def __init__(self) -> None:
                    super().__init__()
                    self.enet = geffnet.create_model(backbone.replace("-", "_"), pretrained=False)
                    self.dropout = nn.Dropout(0.5)
                    in_features = self.enet.classifier.in_features
                    self.myfc = nn.Linear(in_features, 4)
                    self.enet.classifier = nn.Identity()

                def forward(self, inputs: Any) -> Any:
                    features = self.enet(inputs)
                    if features.dim() == 4:
                        features = features.squeeze(-1).squeeze(-1)
                    return self.myfc(self.dropout(features))

            return OfficialEfficientNet()

        if model_type == "vit":
            import timm

            model_name = config["vit_model_name"]

            class OfficialViT(nn.Module):
                def __init__(self) -> None:
                    super().__init__()
                    self.model_name = model_name
                    self.out_dim = 4
                    self.dropout_rate = float(config.get("hyperparameters", {}).get("dropout_rate", 0.5))
                    self.vit_model = timm.create_model(model_name, pretrained=False)
                    self.vit_model.head = nn.Linear(self.vit_model.head.in_features, self.out_dim)
                    self.dropout = nn.Dropout(self.dropout_rate)

                def forward(self, inputs: Any) -> Any:
                    features = self.vit_model.forward_features(inputs)
                    return self.vit_model.head(self.dropout(features[:, 0]))

            return OfficialViT()

        raise RuntimeError(f"Unsupported official screening model_type: {model_type!r}")

    @classmethod
    def is_available(cls) -> bool:
        return cls.load() is not None

    @classmethod
    def weights_path(cls) -> Optional[str]:
        cls.load()
        return cls._weights_path

    @classmethod
    def predict(cls, image_bytes: bytes) -> ScreeningResult:
        """Run official preprocessing, softmax, aggregation and rejection logic."""
        model = cls.load()
        if model is None or cls._config is None or cls._device is None:
            raise RuntimeError(
                "The pretrained oral-lesion screening model is unavailable. "
                "Verify HUGGINGFACE_TOKEN access and model dependencies; the seven-class classifier was not run."
            )

        import torch

        image_size = int(cls._config.get("img_size", 300))
        batch = cls._preprocess(image_bytes, image_size).to(cls._device)
        with torch.inference_mode():
            scores = torch.softmax(model(batch), dim=1)[0].detach().cpu().numpy()

        probabilities = {
            class_name: round(float(scores[index]), 6)
            for index, class_name in enumerate(SCREENING_CLASS_ORDER)
        }
        healthy_probability = probabilities["healthy"]
        unhealthy_probability = round(
            probabilities["benign_lesion"] + probabilities["cancer"] + probabilities["opmd"],
            6,
        )
        settings = get_settings()
        margin = abs(healthy_probability - unhealthy_probability)
        threshold = settings.screening_decision_threshold
        if healthy_probability >= threshold and margin >= settings.screening_min_margin:
            decision: Literal["healthy", "unhealthy", "uncertain"] = "healthy"
            confidence = healthy_probability
        elif unhealthy_probability >= threshold and margin >= settings.screening_min_margin:
            decision = "unhealthy"
            confidence = unhealthy_probability
        else:
            decision = "uncertain"
            confidence = max(healthy_probability, unhealthy_probability)

        return ScreeningResult(
            decision=decision,
            confidence=round(confidence, 6),
            healthy_probability=healthy_probability,
            unhealthy_probability=unhealthy_probability,
            probabilities=probabilities,
        )

    @staticmethod
    def _preprocess(image_bytes: bytes, image_size: int) -> Any:
        """Publisher-required RGB → longest-side resize → square pad → ImageNet norm."""
        import torch

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        width, height = image.size
        if width <= 0 or height <= 0:
            raise ValueError("The uploaded image has invalid dimensions.")
        scale = image_size / max(width, height)
        resized = image.resize(
            (max(1, round(width * scale)), max(1, round(height * scale))),
            Image.Resampling.BILINEAR,
        )
        padded = Image.new("RGB", (image_size, image_size))
        padded.paste(resized, ((image_size - resized.width) // 2, (image_size - resized.height) // 2))
        pixels = np.asarray(padded, dtype=np.float32) / 255.0
        normalized = (pixels - np.asarray(IMAGENET_MEAN, dtype=np.float32)) / np.asarray(
            IMAGENET_STD, dtype=np.float32
        )
        return torch.from_numpy(normalized.transpose(2, 0, 1)).unsqueeze(0)
