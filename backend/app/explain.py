"""Plain-language explanation of a prediction.

A fixed, reviewed text is always available.  If OLLAMA_URL is configured, a local
LLM may rephrase it; any LLM failure falls back to the fixed text.
"""
from __future__ import annotations

import logging

import httpx

from .config import settings

log = logging.getLogger(__name__)

ABOUT = {
    "glioma": (
        "Gliomas are tumours that start in the glial (supporting) cells of the brain. "
        "They range from slow-growing to aggressive, so grading by a specialist is essential."
    ),
    "meningioma": (
        "Meningiomas grow from the meninges, the membranes around the brain. Most are benign "
        "and slow-growing, but size and location decide whether treatment is needed."
    ),
    "pituitary": (
        "Pituitary tumours grow in the pituitary gland at the base of the brain. Most are "
        "benign adenomas, but they can affect hormones and vision."
    ),
    "notumor": "The model did not find patterns it associates with the three tumour types it was trained on.",
}

DISCLAIMER = (
    "This is an AI screening result for education and decision support only. It is not a diagnosis; "
    "a radiologist or neurologist must review the scan."
)


NAMES = {"glioma": "a glioma", "meningioma": "a meningioma", "pituitary": "a pituitary tumour", "notumor": "no tumour"}


def fmt_pct(confidence: float) -> str:
    return ">99.9%" if confidence >= 0.9995 else f"{confidence * 100:.1f}%"


def fixed_explanation(prediction: str, confidence: float, uncertain: bool) -> str:
    pct = fmt_pct(confidence)
    name = NAMES[prediction]
    if uncertain:
        lead = (
            f"The model is unsure about this scan. Its top guess is {name} at {pct}, "
            "which is below the 60% confidence threshold, so the result should be treated as inconclusive."
        )
    elif prediction == "notumor":
        lead = f"The model found no tumour pattern in this scan ({pct} confidence)."
    else:
        lead = f"The scan shows patterns the model associates with {name} ({pct} confidence)."
    return f"{lead} {ABOUT[prediction]} {DISCLAIMER}"


async def explain(prediction: str, confidence: float, uncertain: bool) -> tuple[str, str]:
    """Return (text, source) where source is 'fixed' or 'llm'."""
    base = fixed_explanation(prediction, confidence, uncertain)
    if not settings.ollama_url:
        return base, "fixed"
    prompt = (
        "Rewrite the following note for a patient in clear, calm language, in at most 90 words. "
        "Do not add any medical facts, numbers or advice that are not in the note, and keep the final "
        f"sentence about seeing a specialist.\n\nNote: {base}"
    )
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(
                f"{settings.ollama_url.rstrip('/')}/api/generate",
                json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            )
            r.raise_for_status()
            text = r.json().get("response", "").strip()
        if text:
            return f"{text}\n\n{DISCLAIMER}", "llm"
    except Exception as exc:  # network errors, bad JSON, model missing
        log.warning("LLM explanation failed, using fixed text: %s", exc)
    return base, "fixed"
