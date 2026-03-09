"""
PDF Report Generator
--------------------
Produces a clinical-style PDF from DDSReport using ReportLab.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether,
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER

from models.schemas import DDSReport


BRAND_BLUE = colors.HexColor("#1B4F72")
BRAND_TEAL = colors.HexColor("#148F77")
WARN_RED   = colors.HexColor("#C0392B")
LIGHT_GRAY = colors.HexColor("#F2F3F4")
MED_GRAY   = colors.HexColor("#AAB7B8")


def generate_pdf(report: DDSReport, output_path: Optional[str] = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )

    styles = getSampleStyleSheet()
    H1 = ParagraphStyle("H1", fontSize=18, textColor=BRAND_BLUE, spaceAfter=6, fontName="Helvetica-Bold")
    H2 = ParagraphStyle("H2", fontSize=13, textColor=BRAND_TEAL, spaceAfter=4, fontName="Helvetica-Bold")
    BODY = ParagraphStyle("BODY", fontSize=9, leading=14, spaceAfter=4)
    WARN = ParagraphStyle("WARN", fontSize=9, textColor=WARN_RED, leading=14, spaceAfter=4)
    SMALL = ParagraphStyle("SMALL", fontSize=7.5, textColor=MED_GRAY, leading=11)
    BANNER = ParagraphStyle("BANNER", fontSize=8, textColor=colors.white, backColor=WARN_RED,
                            borderPadding=6, alignment=TA_CENTER, fontName="Helvetica-Bold")

    story = []

    # ── Header ────────────────────────────────────────────────────────────────
    story.append(Paragraph("Ve-Lyra Labs — Agentic Diagnostic Decision Support", H1))
    story.append(Paragraph(f"Case ID: {report.case_id}", BODY))
    story.append(HRFlowable(width="100%", color=BRAND_BLUE, spaceAfter=8))

    # ── Disclaimer banner ─────────────────────────────────────────────────────
    story.append(Paragraph("⚠  RESEARCH / EDUCATION ONLY — NOT FOR CLINICAL USE — NOT A MEDICAL DEVICE", BANNER))
    story.append(Spacer(1, 10))

    # ── Imaging Findings ──────────────────────────────────────────────────────
    story.append(Paragraph("Imaging Findings (CXR Analysis)", H2))
    if report.imaging_findings.findings:
        rows = [["Pathology", "Probability", "Laterality", "Size"]]
        for label, f in report.imaging_findings.findings.items():
            rows.append([label, f"{f.prob:.2%}", f.laterality or "—", f.size or "—"])
        t = Table(rows, hAlign="LEFT", colWidths=[6*cm, 3*cm, 3*cm, 3*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), BRAND_BLUE),
            ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
            ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",   (0,0), (-1,-1), 8.5),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [LIGHT_GRAY, colors.white]),
            ("GRID", (0,0), (-1,-1), 0.4, MED_GRAY),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No significant findings detected above threshold.", BODY))
    story.append(Spacer(1, 10))

    # ── Differentials ─────────────────────────────────────────────────────────
    story.append(Paragraph("Differential Diagnoses", H2))
    for d in report.differentials:
        block = [
            Paragraph(f"{d.rank}. <b>{d.dx}</b>  <font color='gray'>{d.icd10}</font>", BODY),
            Paragraph(d.rationale, BODY),
            Spacer(1, 4),
        ]
        story.append(KeepTogether(block))
    story.append(Spacer(1, 6))

    # ── Red Flags ─────────────────────────────────────────────────────────────
    if report.red_flags:
        story.append(Paragraph("🚨 Red Flags", H2))
        for rf in report.red_flags:
            story.append(Paragraph(f"• {rf}", WARN))
        story.append(Spacer(1, 6))

    # ── Next Steps ────────────────────────────────────────────────────────────
    if report.next_steps:
        story.append(Paragraph("Next Steps / Investigations", H2))
        for ns in report.next_steps:
            story.append(Paragraph(f"• {ns}", BODY))
        story.append(Spacer(1, 6))

    # ── Citations ─────────────────────────────────────────────────────────────
    story.append(Paragraph("Evidence Citations", H2))
    for i, c in enumerate(report.citations):
        line = (
            f"[{i+1}] {c.authors or ''} ({c.year or '?'}). <i>{c.title or 'Untitled'}</i>. "
            f"{c.source or ''}. PMID:{c.pmid or 'N/A'}. "
            f"<i>\"{c.quote[:180]}{'…' if len(c.quote)>180 else ''}\"</i>"
        )
        story.append(Paragraph(line, SMALL))
    story.append(Spacer(1, 10))

    # ── Groundedness note ─────────────────────────────────────────────────────
    if report.groundedness_note:
        story.append(Paragraph(report.groundedness_note, WARN))

    # ── Disclaimer footer ─────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", color=MED_GRAY, spaceBefore=10))
    story.append(Paragraph(report.disclaimer, SMALL))

    doc.build(story)
    pdf_bytes = buf.getvalue()

    if output_path:
        Path(output_path).write_bytes(pdf_bytes)

    return pdf_bytes
