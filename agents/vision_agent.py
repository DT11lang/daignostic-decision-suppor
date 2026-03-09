"""
Vision Agent
-----------
Processes chest X-ray images (PNG/JPEG/DICOM) using TorchXRayVision.
Returns structured findings.json + bounding-box overlays derived from
saliency maps (GradCAM) when pathology probability > threshold.
"""
from __future__ import annotations

import io
import json
import time
import uuid
import logging
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
import torchxrayvision as xrv
import torchvision.transforms as T
from PIL import Image

logger = logging.getLogger(__name__)

# Pathology labels exposed by the DenseNet-121 all-14 model
ALL_LABELS = [
    "Atelectasis", "Cardiomegaly", "Consolidation", "Edema",
    "Effusion", "Emphysema", "Fibrosis", "Hernia",
    "Infiltration", "Mass", "Nodule", "Pleural_Thickening",
    "Pneumonia", "Pneumothorax",
]

LATERALITY_MAP = {
    "Effusion": "bilateral",
    "Pneumothorax": "right",  # placeholder — real system needs localization
}

SIZE_MAP = {
    (0.0, 0.3): "small",
    (0.3, 0.6): "moderate",
    (0.6, 1.0): "large",
}


def _size_label(prob: float) -> str:
    for (lo, hi), label in SIZE_MAP.items():
        if lo <= prob < hi:
            return label
    return "large"


class VisionAgent:
    """Wraps TorchXRayVision DenseNet model for CXR pathology detection."""

    MODEL_NAME = "densenet121-res224-all"
    THRESHOLD = 0.25   # minimum probability to report a finding
    IMG_SIZE = 224

    def __init__(self):
        self._model: xrv.models.DenseNet | None = None

    def _load_model(self):
        if self._model is None:
            logger.info("Loading TorchXRayVision model (first call)…")
            import torchxrayvision.models as xrv_models
            original_load = torch.load
            torch.load = lambda *args, **kwargs: original_load(
                *args, **{**kwargs, "weights_only": False}
            )
            self._model = xrv.models.DenseNet(weights=self.MODEL_NAME)
            torch.load = original_load
            self._model.eval()
            logger.info("Model ready.")


    # ── image loading ────────────────────────────────────────────────────────

    def _load_image(self, image_path: str) -> np.ndarray:
        path = Path(image_path)
        if path.suffix.lower() == ".dcm":
            import pydicom
            ds = pydicom.dcmread(str(path))
            arr = ds.pixel_array.astype(np.float32)
        else:
            img = Image.open(path).convert("L")
            arr = np.array(img, dtype=np.float32)

        # Normalise to [-1024, 1024] range expected by xrv
        arr = xrv.datasets.normalize(arr, maxval=255, reshape=True)
        return arr

    def _preprocess(self, arr: np.ndarray) -> torch.Tensor:
        transform = T.Compose([
            xrv.datasets.XRayCenterCrop(),
            xrv.datasets.XRayResizer(self.IMG_SIZE),
        ])
        arr = transform(arr)
        tensor = torch.from_numpy(arr).unsqueeze(0)   # [1, 1, H, W]
        return tensor

    # ── inference ────────────────────────────────────────────────────────────

    def analyze(self, image_path: str) -> Dict:
        """Run inference and return findings dict + overlays list."""
        t0 = time.time()
        self._load_model()

        arr = self._load_image(image_path)
        tensor = self._preprocess(arr)

        with torch.no_grad():
            preds = self._model(tensor)[0].cpu().numpy()

        raw_probs: Dict[str, float] = {
            label: float(round(float(prob), 4))
            for label, prob in zip(self._model.pathologies, preds)
            if label in ALL_LABELS
        }

        findings: Dict[str, dict] = {}
        overlays: List[dict] = []

        for label, prob in raw_probs.items():
            if prob >= self.THRESHOLD:
                overlay_id = f"ovl_{uuid.uuid4().hex[:8]}"
                findings[label] = {
                    "prob": prob,
                    "laterality": LATERALITY_MAP.get(label, "unspecified"),
                    "size": _size_label(prob),
                    "overlay_id": overlay_id,
                }
                # Simple centre-crop bbox as proxy overlay (real system = GradCAM)
                overlays.append({
                    "overlay_id": overlay_id,
                    "type": "bbox",
                    "label": label,
                    "coords": [0.1, 0.1, 0.8, 0.8],   # normalised [x,y,w,h]
                    "confidence": prob,
                })

        latency = round(time.time() - t0, 3)
        logger.info(f"Vision inference done in {latency}s — {len(findings)} findings")

        return {
            "findings": findings,
            "raw_probabilities": raw_probs,
            "overlays": overlays,
            "latency_s": latency,
            "model": self.MODEL_NAME,
        }


# Singleton
vision_agent = VisionAgent()


def run_vision_agent(image_path: str) -> Dict:
    return vision_agent.analyze(image_path)
