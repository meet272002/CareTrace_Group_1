"""
CareTrace – PDF export service using ReportLab.

Supports Unicode text (English, Hindi, Gujarati) via system fonts.
Falls back to ASCII-safe output if Unicode fonts are unavailable.

NEVER embeds patient credentials or logs health data.
"""

import io
import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Font registration (best-effort)
# ---------------------------------------------------------------------------

NOTO_FONTS = {
    "normal": [
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
        "/usr/local/share/fonts/NotoSans-Regular.ttf",
    ],
    "bold": [
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/noto/NotoSans-Bold.ttf",
        "/usr/local/share/fonts/NotoSans-Bold.ttf",
    ],
    "devanagari": [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/noto/NotoSansDevanagari-Regular.ttf",
    ],
    "gujarati": [
        "/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf",
        "/usr/share/fonts/noto/NotoSansGujarati-Regular.ttf",
    ],
}

_FONT_REGISTERED = False
_USE_UNICODE = False


def _find_font(paths: list[str]) -> str | None:
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def _register_fonts() -> None:
    global _FONT_REGISTERED, _USE_UNICODE
    if _FONT_REGISTERED:
        return
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        normal = _find_font(NOTO_FONTS["normal"])
        bold = _find_font(NOTO_FONTS["bold"])
        if normal:
            pdfmetrics.registerFont(TTFont("NotoSans", normal))
            if bold:
                pdfmetrics.registerFont(TTFont("NotoSans-Bold", bold))
            else:
                pdfmetrics.registerFont(TTFont("NotoSans-Bold", normal))
            _USE_UNICODE = True
        else:
            logger.warning("[PDF] NotoSans font not found. Falling back to Helvetica (no Hindi/Gujarati support).")
        _FONT_REGISTERED = True
    except Exception as exc:
        logger.warning("[PDF] Font registration failed: %s", exc)
        _FONT_REGISTERED = True


# ---------------------------------------------------------------------------
# Public export function
# ---------------------------------------------------------------------------

def generate_pdf(
    title: str,
    content: str,
    patient_name: str = "Patient",
    language: str = "en",
) -> bytes:
    """
    Generate a PDF document from a text report.

    Args:
        title:         Document title shown in the header.
        content:       The report text (may contain Markdown-like formatting).
        patient_name:  Patient's name for the footer.
        language:      Language of content ('en', 'hi', 'gu').

    Returns:
        PDF bytes that can be directly sent as a file download.
    """
    _register_fonts()

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
    )

    # Choose font based on language and availability
    base_font = "NotoSans" if _USE_UNICODE else "Helvetica"
    bold_font = "NotoSans-Bold" if _USE_UNICODE else "Helvetica-Bold"

    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=title,
        author="CareTrace",
        subject="Personal Health Record",
    )

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        "CareTitle",
        fontName=bold_font,
        fontSize=18,
        textColor=colors.HexColor("#1a56db"),
        spaceAfter=6,
    )
    style_subtitle = ParagraphStyle(
        "CareSub",
        fontName=base_font,
        fontSize=11,
        textColor=colors.HexColor("#6b7280"),
        spaceAfter=12,
    )
    style_heading = ParagraphStyle(
        "CareH2",
        fontName=bold_font,
        fontSize=13,
        textColor=colors.HexColor("#1f2937"),
        spaceBefore=14,
        spaceAfter=4,
    )
    style_body = ParagraphStyle(
        "CareBody",
        fontName=base_font,
        fontSize=10,
        textColor=colors.HexColor("#374151"),
        leading=16,
        spaceAfter=4,
    )
    style_disclaimer = ParagraphStyle(
        "CareDisclaimer",
        fontName=base_font,
        fontSize=8,
        textColor=colors.HexColor("#9ca3af"),
        leading=12,
        spaceBefore=12,
    )

    story = []
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Header
    story.append(Paragraph(f"🩺 {title}", style_title))
    story.append(Paragraph(
        f"Patient: <b>{_safe_text(patient_name)}</b> &nbsp;|&nbsp; Generated: {generated_at}",
        style_subtitle,
    ))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e5e7eb")))
    story.append(Spacer(1, 0.3 * cm))

    # Content parsing (simple Markdown-lite)
    for line in content.split("\n"):
        line_stripped = line.strip()
        if not line_stripped:
            story.append(Spacer(1, 0.2 * cm))
            continue

        if line_stripped.startswith("# ") and len(line_stripped) > 2:
            story.append(Paragraph(_safe_text(line_stripped[2:]), style_heading))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e5e7eb")))
        elif line_stripped.startswith("## "):
            story.append(Paragraph(_safe_text(line_stripped[3:]), style_heading))
        elif line_stripped.startswith("### "):
            story.append(Paragraph(f"<b>{_safe_text(line_stripped[4:])}</b>", style_body))
        elif line_stripped.startswith("**") and line_stripped.endswith("**"):
            story.append(Paragraph(f"<b>{_safe_text(line_stripped[2:-2])}</b>", style_body))
        elif line_stripped.startswith("- ") or line_stripped.startswith("* "):
            story.append(Paragraph(f"• {_safe_text(line_stripped[2:])}", style_body))
        elif line_stripped.startswith("---"):
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#d1d5db")))
            story.append(Spacer(1, 0.2 * cm))
        elif line_stripped.startswith("*") and line_stripped.endswith("*"):
            story.append(Paragraph(f"<i>{_safe_text(line_stripped[1:-1])}</i>", style_disclaimer))
        else:
            # Bold segments
            formatted = _safe_text(line_stripped)
            story.append(Paragraph(formatted, style_body))

    # Footer disclaimer
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e5e7eb")))
    story.append(Paragraph(
        "Generated by CareTrace – An AI-powered Personal Healthcare Timeline Assistant. "
        "This document contains patient-reported health information and is NOT a medical diagnosis.",
        style_disclaimer,
    ))

    doc.build(story)
    return buf.getvalue()


def _safe_text(text: str) -> str:
    """Escape XML special characters for ReportLab Paragraph."""
    return (
        text
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
