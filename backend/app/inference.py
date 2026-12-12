"""Brain MRI tumour classification (ResNet-50, ONNX Runtime) and Grad-CAM heatmaps.

The network ends in global average pooling followed by one linear layer, so the
Grad-CAM channel weights for class c are exactly fc.weight[c] / (H*W).  The exported
ONNX graph therefore computes the class activation maps itself (output "cam",
N x 4 x 7 x 7) - no PyTorch or autograd is needed at run time.
"""
from __future__ import annotations

import base64
import io
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps, UnidentifiedImageError

CLASSES = ["glioma", "meningioma", "notumor", "pituitary"]
LABELS = {
    "glioma": "Glioma",
    "meningioma": "Meningioma",
    "notumor": "No tumour",
    "pituitary": "Pituitary tumour",
}
IMG_SIZE = 224
MEAN = np.array([0.5, 0.5, 0.5], np.float32)  # must match training preprocessing
STD = np.array([0.5, 0.5, 0.5], np.float32)
UNCERTAIN_BELOW = 0.60  # top-class probability under this is reported as uncertain


class InvalidImageError(ValueError):
    """The upload is not a readable image or does not look like a brain MRI."""


@dataclass
class Prediction:
    prediction: str
    label: str
    confidence: float
    probabilities: dict[str, float]
    uncertain: bool
    heatmap_jpeg: bytes
    original_jpeg: bytes
    warnings: list[str]

    def heatmap_b64(self) -> str:  # noqa: D102
        return base64.b64encode(self.heatmap_jpeg).decode()


def decode_image(data: bytes) -> Image.Image:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise InvalidImageError("The file is not a readable image (use JPG or PNG).") from exc
    img = ImageOps.exif_transpose(img)
    if img.width < 64 or img.height < 64:
        raise InvalidImageError("The image is too small; upload a scan at least 64x64 pixels.")
    return img.convert("RGB")


def check_looks_like_mri(img: Image.Image) -> list[str]:
    """Reject colour photos; MRI scans are greyscale with a dark background."""
    a = np.asarray(img.resize((128, 128)), np.float32)
    colourfulness = float(np.mean(np.abs(a[..., 0] - a[..., 1]) + np.abs(a[..., 1] - a[..., 2])))
    if colourfulness > 30:
        raise InvalidImageError(
            "This looks like a colour photo, not a brain MRI. Please upload a greyscale MRI slice."
        )
    warnings = []
    grey = a.mean(axis=2)
    if colourfulness > 8:
        warnings.append("The image contains colour; MRI scans are normally greyscale.")
    if (grey < 30).mean() < 0.15:
        warnings.append("The image has little dark background, which is unusual for an MRI slice.")
    return warnings


def preprocess(img: Image.Image) -> np.ndarray:
    """Resize to 224x224, convert to greyscale (as in training), replicate to 3 channels, normalise."""
    grey = img.resize((IMG_SIZE, IMG_SIZE), Image.BILINEAR).convert("L")
    a = np.asarray(grey, np.float32)[..., None].repeat(3, axis=2) / 255.0
    a = (a - MEAN) / STD
    return a.transpose(2, 0, 1)[None].astype(np.float32)


def softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max())
    return e / e.sum()



def render_heatmap(img: Image.Image, cam: np.ndarray, show: bool) -> bytes:
    base = np.asarray(img.resize((IMG_SIZE * 2, IMG_SIZE * 2), Image.BILINEAR))
    if show:
        cam = cv2.resize(cam, (base.shape[1], base.shape[0]), interpolation=cv2.INTER_CUBIC)
        cam = np.clip(cam, 0.0, 1.0)
        heat = cv2.applyColorMap(np.uint8(255 * cam), cv2.COLORMAP_JET)
        heat = cv2.cvtColor(heat, cv2.COLOR_BGR2RGB)  # OpenCV colour maps are BGR
        # show only the stronger attention: fully clear below 25%, ramping to 60% opacity at the peak
        alpha = (0.6 * np.clip((cam - 0.25) / 0.75, 0.0, 1.0))[..., None]
        base = (base * (1 - alpha) + heat * alpha).astype(np.uint8)
    out = Image.fromarray(base)
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def to_jpeg(img: Image.Image, size: int = 448) -> bytes:
    img = img.copy()
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


class BrainTumorModel:
    def __init__(self, model_path: Path):
        if not Path(model_path).exists():
            raise FileNotFoundError(f"Model not found at {model_path}")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        outputs = [o.name for o in self.session.get_outputs()]
        if "logits" not in outputs or "cam" not in outputs:
            raise RuntimeError(f"Model must expose 'logits' and 'cam' outputs, got {outputs}")
        self._lock = threading.Lock()

    def predict(self, data: bytes) -> Prediction:
        img = decode_image(data)
        warnings = check_looks_like_mri(img)
        x = preprocess(img)
        with self._lock:
            logits, cams = self.session.run(["logits", "cam"], {self.input_name: x})
        probs = softmax(logits[0].astype(np.float64))
        idx = int(probs.argmax())
        cls = CLASSES[idx]
        confidence = float(probs[idx])
        uncertain = confidence < UNCERTAIN_BELOW
        if uncertain:
            warnings.append("The model is not confident about this scan; treat the result as inconclusive.")

        # Grad-CAM for the predicted class (exact for GAP + linear head)
        cam = np.maximum(cams[0, idx], 0)  # (7, 7)
        cam = cam / cam.max() if cam.max() > 0 else cam
        heatmap = render_heatmap(img, cam, show=cls != "notumor")

        return Prediction(
            prediction=cls,
            label=LABELS[cls],
            confidence=round(confidence, 4),
            probabilities={c: round(float(p), 4) for c, p in zip(CLASSES, probs)},
            uncertain=uncertain,
            heatmap_jpeg=heatmap,
            original_jpeg=to_jpeg(img),
            warnings=warnings,
        )


_model: BrainTumorModel | None = None
_model_lock = threading.Lock()


def get_model(path: Path) -> BrainTumorModel:
    global _model
    with _model_lock:
        if _model is None:
            _model = BrainTumorModel(path)
    return _model
