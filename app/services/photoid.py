"""Identify a fish from a photo with the trained ONNX model (see ml/train.py, docs/MODEL_CARD.md).

The model file is not in git (about 80 MB). `python -m ml.publish` copies it to models/. When it is
missing the page says the feature is unavailable; nothing else in the app depends on it.

The answer is deliberately cautious: one species is named only when the calibrated confidence is at
least the threshold measured on validation photos; otherwise the top candidates are shown as candidates.
"""
from __future__ import annotations

import json
import threading
from io import BytesIO
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

from ..extensions import db
from ..models import Species

MAX_PIXELS = 40_000_000
TOP_N = 5


class PhotoIdError(ValueError):
    """Message is an i18n key."""


class _Model:
    def __init__(self, directory: Path):
        import numpy as np  # imported late: the rest of the app works without onnxruntime
        import onnxruntime as ort

        self.np = np
        self.meta = json.loads((directory / "fishid_labels.json").read_text(encoding="utf-8"))
        self.session = ort.InferenceSession(str(directory / "fishid.onnx"), providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        cfg = self.meta.get("inference", {})
        self.mults = cfg.get("mults", [1.0])
        self.mirror = cfg.get("mirror", False)

    def logits(self, image: Image.Image):
        np, size = self.np, self.meta["input_size"]
        mean = np.array(self.meta["mean"], dtype="float32")[:, None, None]
        std = np.array(self.meta["std"], dtype="float32")[:, None, None]
        total = 0
        for m in self.mults:
            side = int(round(size * m / 4) * 4)
            arr = np.asarray(image.resize((side, side), Image.BILINEAR), dtype="float32").transpose(2, 0, 1) / 255.0
            batch = ((arr - mean) / std)[None]
            views = [batch] + ([batch[..., ::-1].copy()] if self.mirror else [])
            for v in views:
                out = self.session.run(None, {self.input: v})[0][0]
                total = total + _softmax(out / self.meta["temperature"], np) / (len(views) * len(self.mults))
        return total


def _softmax(x, np):
    e = np.exp(x - x.max())
    return e / e.sum()


_lock = threading.Lock()
_cache: dict = {}


def _model() -> _Model | None:
    directory = Path(current_app.config["PHOTOID_MODEL_DIR"])
    key = str(directory)
    with _lock:
        if key not in _cache:
            try:
                _cache[key] = _Model(directory)
            except (FileNotFoundError, ImportError):
                _cache[key] = None
        return _cache[key]


def available() -> bool:
    return _model() is not None


def reset_cache() -> None:
    _cache.clear()


def load_image(data: bytes) -> Image.Image:
    try:
        probe = Image.open(BytesIO(data))
        if probe.width * probe.height > MAX_PIXELS:
            raise PhotoIdError("photoid_bad_photo")
        im = ImageOps.exif_transpose(probe)  # phone photos carry their rotation in EXIF
        im.load()
        return im.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoIdError("photoid_bad_photo") from exc


def identify(data: bytes) -> dict:
    """Returns {confident, threshold, candidates:[{species_id, scientific, probability}]}. The photo is not stored."""
    model = _model()
    if model is None:
        raise PhotoIdError("photoid_unavailable")
    probs = model.logits(load_image(data))
    order = probs.argsort()[::-1]
    classes = model.meta["classes"]
    by_aphia = {s.aphia_id: s for s in Species.query.filter(
        Species.aphia_id.in_([classes[i]["aphia_id"] for i in order[:TOP_N]])).all()}
    candidates = []
    for i in order[:TOP_N]:
        sp = by_aphia.get(classes[i]["aphia_id"])
        if sp is not None:
            candidates.append({"species_id": sp.id, "scientific": sp.scientific_name, "probability": float(probs[i])})
    threshold = float(model.meta.get("answer_threshold", 0.8))
    return {"confident": bool(candidates and candidates[0]["probability"] >= threshold),
            "threshold": threshold, "candidates": candidates, "n_classes": len(classes)}
