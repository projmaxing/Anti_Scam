"""Synthetic-image scoring with a quantised Swin Transformer (ONNX).

Backend model: Smogy/SMOGY-Ai-images-detector (CC-BY-NC-4.0), exported to ONNX
by onnx-community and run locally with ONNX Runtime. The model was fine-tuned
from Organika/sdxl-detector. Class index 0 = artificial, 1 = human.
https://huggingface.co/onnx-community/SMOGY-Ai-images-detector-ONNX

The forensic checks (ELA, noise residual, clipping, EXIF) are auxiliary
indicators only. They are never used as a substitute for the model score.
"""
from __future__ import annotations

import io
import time
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter

ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
IMAGE_MODEL_PATH = ARTIFACT_DIR / "image_model.onnx"
INPUT_SIZE = 224
IMAGENET_MEAN = np.asarray([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.asarray([0.229, 0.224, 0.225], dtype=np.float32)


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


class ImageDetector:
    def __init__(self, model_path: Path = IMAGE_MODEL_PATH) -> None:
        self.model_path = model_path
        self._session: ort.InferenceSession | None = None

    @property
    def session(self) -> ort.InferenceSession:
        if self._session is None:
            if not self.model_path.exists():
                raise FileNotFoundError(f"Image model not found at {self.model_path}")
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            self._session = ort.InferenceSession(
                str(self.model_path), sess_options=options, providers=["CPUExecutionProvider"]
            )
        return self._session

    def _score(self, image: Image.Image) -> tuple[float, float]:
        """Return (probability of synthetic/artificial, latency in milliseconds)."""
        started = time.perf_counter()
        resized = ImageOps.exif_transpose(image).convert("RGB").resize((INPUT_SIZE, INPUT_SIZE), Image.BICUBIC)
        array = np.asarray(resized, dtype=np.float32) / 255.0
        array = (array - IMAGENET_MEAN) / IMAGENET_STD
        tensor = np.ascontiguousarray(array.transpose(2, 0, 1)[None], dtype=np.float32)
        session = self.session
        logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0].astype(np.float64)
        shifted = np.exp(logits - logits.max())
        probabilities = shifted / shifted.sum()
        return float(probabilities[0]), (time.perf_counter() - started) * 1000.0

    @staticmethod
    def _forensics(image: Image.Image) -> dict[str, Any]:
        rgb = image.convert("RGB")
        rgb.thumbnail((1024, 1024))

        # Error Level Analysis: re-save at JPEG quality 90 and measure the change.
        buffer = io.BytesIO()
        rgb.save(buffer, format="JPEG", quality=90)
        recompressed = Image.open(io.BytesIO(buffer.getvalue())).convert("RGB")
        diff = np.abs(np.asarray(rgb, np.float32) - np.asarray(recompressed, np.float32)).mean(axis=2)
        height, width = diff.shape
        grid_h, grid_w = max(height // 8, 1), max(width // 8, 1)
        blocks = diff[: grid_h * 8, : grid_w * 8].reshape(grid_h, 8, grid_w, 8).mean(axis=(1, 3))
        ela_mean = float(diff.mean())
        ela_peak_ratio = float(blocks.max() / (blocks.mean() + 1e-6))

        # High-pass noise residual. High variation between blocks means that
        # some regions have a different noise profile from the rest of the image.
        gray = np.asarray(rgb.convert("L"), dtype=np.float32) / 255.0
        residual = gray - gaussian_filter(gray, sigma=1.2)
        block = 24
        noise_h, noise_w = max(height // block, 1), max(width // block, 1)
        residual_blocks = residual[: noise_h * block, : noise_w * block].reshape(noise_h, block, noise_w, block).std(axis=(1, 3))
        noise_cv = float(residual_blocks.std() / (residual_blocks.mean() + 1e-6))

        pixels = np.asarray(rgb, dtype=np.uint8)
        highlight_clip = float((pixels.max(axis=2) >= 250).mean())
        return {
            "ela_mean": round(ela_mean, 3),
            "ela_peak_ratio": round(ela_peak_ratio, 2),
            "noise_variation": round(noise_cv, 3),
            "highlight_clipping": round(highlight_clip, 4),
        }

    @staticmethod
    def _level_for_probability(probability: float) -> str:
        if probability >= 0.80:
            return "high"
        if probability >= 0.60:
            return "elevated"
        if probability >= 0.35:
            return "inconclusive"
        return "low"

    def analyze(self, path: str | Path) -> dict[str, Any]:
        started = time.perf_counter()
        with Image.open(path) as opened:
            opened.load()
            fmt = (opened.format or "unknown").upper()
            width, height = opened.size
            exif_present = bool(opened.getexif())
            has_alpha = opened.mode in ("RGBA", "LA") or "transparency" in opened.info
            image = ImageOps.exif_transpose(opened).convert("RGB")

        probability, model_ms = self._score(image)
        forensics = self._forensics(image)
        confidence = abs(probability - 0.5) * 2.0

        indicators: list[dict[str, Any]] = [
            {
                "name": "Generator fingerprint",
                "score": _round(probability),
                "level": self._level_for_probability(probability),
                "detail": (
                    f"The image classifier gives a {probability * 100:.1f}% probability that the image is "
                    "AI-generated, based on visual patterns learned from real and synthetic images."
                ),
            },
            {
                "name": "Compression consistency",
                "score": _round(min(forensics["ela_peak_ratio"] / 12.0, 1.0)),
                "level": "elevated" if forensics["ela_peak_ratio"] >= 8.0 else "low",
                "detail": (
                    f"Error Level Analysis found a peak-to-mean block ratio of {forensics['ela_peak_ratio']:.2f}. "
                    "A high ratio can indicate local re-compression or editing. It can also occur in normal photos."
                ),
            },
            {
                "name": "Noise residual consistency",
                "score": _round(min(forensics["noise_variation"] / 2.5, 1.0)),
                "level": "elevated" if forensics["noise_variation"] >= 2.0 else "low",
                "detail": (
                    f"Noise variation across blocks is {forensics['noise_variation']:.2f}. "
                    "Very uneven noise can come from retouching, denoising or generation. Studio lighting can also cause it."
                ),
            },
            {
                "name": "Embedded camera metadata",
                "score": 1.0 if exif_present else 0.0,
                "level": "low" if exif_present else "informational",
                "detail": (
                    "EXIF metadata is present."
                    if exif_present
                    else "No EXIF metadata is present. Marketplace exports and screenshots often remove it, so this alone is not evidence of manipulation."
                ),
            },
        ]

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        authenticity = 1.0 - probability
        if probability >= 0.80:
            summary = "Strong synthetic-image signal from the vision model."
        elif probability >= 0.60:
            summary = "Elevated synthetic-image signal. A human review is recommended."
        elif probability >= 0.35:
            summary = "Uncertain result. The image sits near the model's decision boundary."
        else:
            summary = "The vision model does not show a strong synthetic-image signal."

        return {
            "available": True,
            "ai_probability": _round(probability),
            "authenticity_probability": _round(authenticity),
            "confidence": _round(confidence),
            "model": "SMOGY AI-image detector · Swin Transformer · int8 ONNX",
            "model_version": "1.0.0",
            "summary": summary,
            "indicators": indicators,
            "forensics": {
                **forensics,
                "format": fmt,
                "width": int(width),
                "height": int(height),
                "has_alpha_channel": bool(has_alpha),
                "exif_present": exif_present,
            },
            "latency_ms": _round(model_ms, 1),
            "elapsed_ms": _round(elapsed_ms, 1),
        }


def unavailable_analysis(reason: str) -> dict[str, Any]:
    return {
        "available": False,
        "ai_probability": 0.0,
        "authenticity_probability": 0.0,
        "confidence": 0.0,
        "model": "SMOGY AI-image detector · Swin Transformer · int8 ONNX",
        "model_version": "1.0.0",
        "summary": reason,
        "indicators": [],
        "forensics": {},
        "latency_ms": 0.0,
        "elapsed_ms": 0.0,
    }


_detector: ImageDetector | None = None


def get_image_detector() -> ImageDetector:
    global _detector
    if _detector is None:
        _detector = ImageDetector()
    return _detector
