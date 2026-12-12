"""PDF diagnostic report (ReportLab)."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .explain import DISCLAIMER, fmt_pct
from .inference import LABELS

ACCENT = colors.HexColor("#0e6e68")
HEADER = colors.HexColor("#1b2730")
LIGHT = colors.HexColor("#e6f2f1")
BORDER = colors.HexColor("#e2e8f0")
GREY = colors.HexColor("#64748b")
INK = colors.HexColor("#0f172a")
RED, AMBER, GREEN = colors.HexColor("#dc2626"), colors.HexColor("#d97706"), colors.HexColor("#059669")

S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=colors.white),
    "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=9.5, leading=13, textColor=colors.white),
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=ACCENT, spaceAfter=4),
    "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=GREY),
    "value": ParagraphStyle("value", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=14.5, textColor=INK),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=11, textColor=GREY),
    "disc": ParagraphStyle("disc", fontName="Helvetica", fontSize=8, leading=11, textColor=AMBER, alignment=TA_CENTER),
}


def P(text: object, style: str = "body") -> Paragraph:
    return Paragraph(escape(str(text)), S[style])


def _grid(rows, widths, bg=colors.white):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.8, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def _fit_image(jpeg: bytes, max_w: float, max_h: float) -> Image:
    img = Image(io.BytesIO(jpeg))
    ratio = min(max_w / img.imageWidth, max_h / img.imageHeight)
    img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
    return img


def build_report(record: dict, doctor_name: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm,
                            title="Brain MRI AI Report", author="MediAI")
    width = A4[0] - 36 * mm
    created = record["created_at"]
    if isinstance(created, datetime) and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    patient = record.get("patient", {})
    el = []

    header = Table([[P("MediAI Diagnostics", "title"),
                     P("Brain MRI tumour screening report - AI decision support", "sub")]],
                   colWidths=[width * 0.48, width * 0.52])
    header.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HEADER),
                                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                                ("LEFTPADDING", (0, 0), (-1, -1), 12)]))
    el += [header, Spacer(1, 3.5 * mm)]

    el.append(_grid([
        [P("REPORT ID", "label"), P("DATE (UTC)", "label"), P("REQUESTED BY", "label")],
        [P(f"RPT-{record['_id'][:12].upper()}", "value"), P(created.strftime("%d %b %Y, %H:%M"), "value"),
         P(doctor_name, "value")],
    ], [width / 3] * 3, colors.HexColor("#f8fafc")))
    el.append(Spacer(1, 3.5 * mm))

    el.append(P("Patient", "h"))
    age = patient.get("patient_age")
    el.append(_grid([
        [P("NAME", "label"), P("PATIENT ID", "label"), P("AGE", "label"), P("GENDER", "label")],
        [P(patient.get("patient_name") or "Not given", "value"), P(patient.get("patient_id") or "Not given", "value"),
         P(age if age is not None else "Not given", "value"), P(patient.get("patient_gender") or "Not given", "value")],
    ], [width * 0.34, width * 0.26, width * 0.14, width * 0.26], LIGHT))
    el.append(Spacer(1, 3.5 * mm))

    el.append(P("AI result", "h"))
    conf = record["confidence"]
    if record.get("uncertain"):
        status, colour = "Inconclusive - low model confidence", AMBER
    elif record["prediction"] == "notumor":
        status, colour = "No tumour pattern detected", GREEN
    else:
        status, colour = "Tumour pattern detected", RED
    el.append(_grid([
        [P("PREDICTED CLASS", "label"), P("CONFIDENCE", "label"), P("STATUS", "label")],
        [P(LABELS[record["prediction"]], "value"), P(fmt_pct(conf), "value"),
         Paragraph(escape(status), ParagraphStyle("st", parent=S["value"], textColor=colour))],
    ], [width * 0.34, width * 0.2, width * 0.46]))
    el.append(Spacer(1, 3 * mm))
    rows = [[P("CLASS", "label"), P("PROBABILITY", "label")]]
    for cls, p in sorted(record["probabilities"].items(), key=lambda kv: -kv[1]):
        rows.append([P(LABELS[cls]), P(fmt_pct(p) if p >= 0.9995 else ("<0.1%" if p < 0.0005 else f"{p * 100:.1f}%"))])
    el.append(_grid(rows, [width * 0.7, width * 0.3]))
    el.append(Spacer(1, 3.5 * mm))

    el.append(P("Scan and model attention (Grad-CAM)", "h"))
    img_w = width / 2 - 6 * mm
    el.append(Table([[P("Uploaded scan", "label"), P("Grad-CAM heatmap", "label")],
                     [_fit_image(record["original_jpeg"], img_w, 56 * mm),
                      _fit_image(record["heatmap_jpeg"], img_w, 56 * mm)]],
                    colWidths=[width / 2, width / 2],
                    style=[("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    el.append(Spacer(1, 2 * mm))
    el.append(P("Red and yellow areas influenced the prediction most; blue areas least. "
                "The heatmap shows where the model looked, not the exact tumour boundary.", "small"))
    el.append(Spacer(1, 3.5 * mm))

    el.append(P("Explanation", "h"))
    for para in record["explanation"].replace(DISCLAIMER, "").strip().split("\n\n"):
        if para.strip():
            el.append(P(para.strip()))
    el += [Spacer(1, 4 * mm), HRFlowable(width="100%", thickness=0.8, color=BORDER), Spacer(1, 3 * mm),
           P(DISCLAIMER, "disc"), Spacer(1, 2 * mm),
           P("Model: ResNet-50 classifier (glioma, meningioma, pituitary, no tumour) with Grad-CAM. "
             "Generated by MediAI Diagnostics.", "small")]
    doc.build(el)
    return buf.getvalue()
