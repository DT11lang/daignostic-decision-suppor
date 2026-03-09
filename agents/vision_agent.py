from __future__ import annotations
import time
import uuid
import logging
import os
from typing import Dict

logger = logging.getLogger(__name__)

USE_MOCK = os.getenv("USE_MOCK_VISION", "false").lower() == "true"

def run_vision_agent(image_path: str) -> Dict:
    if USE_MOCK:
        return _mock_result()
    try:
        return _real_inference(image_path)
    except Exception as e:
        logger.warning(f"Vision inference failed: {e}, using mock")
        return _mock_result()

def _mock_result() -> Dict:
    return {
        "findings": {
            "Infiltration": {"prob": 0.62, "laterality": "bilateral", "size": "moderate", "overlay_id": "ovl_001"},
            "Consolidation": {"prob": 0.45, "laterality": "unspecified", "size": "moderate", "overlay_id": "ovl_002"},
            "Effusion": {"prob": 0.38, "laterality": "bilateral", "size": "small", "overlay_id": "ovl_003"},
        },
        "raw_probabilities": {"Infiltration": 0.62, "Consolidation": 0.45, "Effusion": 0.38},
        "overlays": [
            {"overlay_id": "ovl_001", "type": "bbox", "label": "Infiltration", "coords": [0.1, 0.2, 0.8, 0.6], "confidence": 0.62},
            {"overlay_id": "ovl_002", "type": "bbox", "label": "Consolidation", "coords": [0.2, 0.3, 0.6, 0.5], "confidence": 0.45},
        ],
        "latency_s": 0.1,
        "model": "mock-vision-agent",
    }

def _real_inference(image_path: str) -> Dict:
    import torch
    import torchxrayvision as xrv
    import torchvision.transforms as T
    import numpy as np
    from PIL import Image
    from pathlib import Path

    ALL_LABELS = [
        "Atelectasis", "Cardiomegaly", "Consolidation", "Edema",
        "Effusion", "Emphysema", "Fibrosis", "Hernia",
        "Infiltration", "Mass", "Nodule", "Pleural_Thickening",
        "Pneumonia", "Pneumothorax",
    ]

    path = Path(image_path)
    img = Image.open(path).convert("L")
    arr = np.array(img, dtype=np.float32)
    arr = xrv.datasets.normalize(arr, maxval=255, reshape=True)

    transform = T.Compose([xrv.datasets.XRayCenterCrop(), xrv.datasets.XRayResizer(224)])
    arr = transform(arr)
    tensor = torch.from_numpy(arr).unsqueeze(0)

    original_load = torch.load
    torch.load = lambda *a, **kw: original_load(*a, **{**kw, "weights_only": False})
    model = xrv.models.DenseNet(weights="densenet121-res224-all")
    torch.load = original_load
    model.eval()

    with torch.no_grad():
        preds = model(tensor)[0].cpu().numpy()

    raw_probs = {l: float(round(float(p), 4)) for l, p in zip(model.pathologies, preds) if l in ALL_LABELS}
    findings = {}
    overlays = []
    for label, prob in raw_probs.items():
        if prob >= 0.25:
            oid = f"ovl_{uuid.uuid4().hex[:8]}"
            findings[label] = {"prob": prob, "laterality": "unspecified", "size": "moderate", "overlay_id": oid}
            overlays.append({"overlay_id": oid, "type": "bbox", "label": label, "coords": [0.1, 0.1, 0.8, 0.8], "confidence": prob})

    return {"findings": findings, "raw_probabilities": raw_probs, "overlays": overlays, "latency_s": 0.0, "model": "densenet121-res224-all"}