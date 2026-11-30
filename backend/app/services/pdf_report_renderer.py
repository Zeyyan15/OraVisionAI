"""
OraVisionAI — Clinical PDF Report Renderer

Turns a report snapshot into a branded A4 document with ReportLab.

What the document may show: it can be downloaded by the patient, their linked dentist
and administrators, so it carries only patient-appropriate content. The dentist-only
knowledge source, unfinished assessment drafts, private appointment notes and internal
storage paths are never printed.

All text from users is escaped before it reaches ReportLab, which would otherwise
read it as markup (including image tags that load files).
"""

from __future__ import annotations

import datetime
import io
import logging
from functools import lru_cache, partial
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Flowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logger = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parent.parent / "assets"
LOGO_PATH = ASSETS / "logo.png"

# Brand palette, sampled from the logo
NAVY = colors.HexColor("#003060")
TEAL = colors.HexColor("#148F81")
INK = colors.HexColor("#14293D")
MUTED = colors.HexColor("#5C7083")
LINE = colors.HexColor("#D9E4EA")
TINT = colors.HexColor("#F3F8F9")
TEAL_TINT = colors.HexColor("#E7F6F3")

TONES = {  # (text, background)
    "red": (colors.HexColor("#9F1C14"), colors.HexColor("#FDECEA")),
    "amber": (colors.HexColor("#7A4B00"), colors.HexColor("#FFF4DC")),
    "green": (colors.HexColor("#11633B"), colors.HexColor("#E6F6ED")),
    "teal": (NAVY, TEAL_TINT),
    "plain": (INK, TINT),
}

RISK_TIERS: List[Tuple[str, str, colors.Color]] = [
    ("low", "Low", colors.HexColor("#1F8A55")),
    ("moderate", "Moderate", colors.HexColor("#B7791F")),
    ("high", "High", colors.HexColor("#C2540C")),
    ("critical", "Critical", colors.HexColor("#B42318")),
]

XAI_METHODS = {
    "occlusion_sensitivity": ("Occlusion sensitivity", "Shows where hiding part of the photo changed the score most."),
    "grad_cam": ("Grad-CAM", "Shows areas whose features most raised the leading category."),
    "grad_cam_plus_plus": ("Grad-CAM++", "A refinement of Grad-CAM for smaller or repeated areas."),
    "layer_cam": ("Layer-CAM", "A finer-grained map from an intermediate model layer."),
    "score_cam": ("Score-CAM", "Weights model feature maps by their effect on the score."),
    "integrated_gradients": ("Integrated gradients", "Attributes the score to individual pixels."),
}

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 16 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
FRAME_PADDING = 6  # points ReportLab adds inside the page frame
IMAGE_MAX_PIXELS = 1400


# =============================================================================
# Fonts and text
# =============================================================================


@lru_cache
def _fonts() -> Tuple[str, str, str]:
    """Registers the brand font and returns (regular, medium, bold) font names."""
    try:
        for name, weight in (("PJS", 400), ("PJS-Medium", 500), ("PJS-SemiBold", 600), ("PJS-Bold", 700)):
            pdfmetrics.registerFont(TTFont(name, str(ASSETS / "fonts" / f"PlusJakartaSans-{weight}.ttf")))
        pdfmetrics.registerFontFamily("PJS", normal="PJS", bold="PJS-Bold", italic="PJS", boldItalic="PJS-Bold")
        return "PJS", "PJS-SemiBold", "PJS-Bold"
    except Exception as exc:  # the report must still be produced without the brand font
        logger.warning("Brand font unavailable, using Helvetica: %s", exc)
        return "Helvetica", "Helvetica-Bold", "Helvetica-Bold"


def _clean(value: Any) -> str:
    """Plain text that the report font can draw. Unsupported characters become '?'."""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    font = pdfmetrics.getFont(_fonts()[0])
    glyphs = getattr(font.face, "charToGlyph", None)
    if glyphs is None:
        return text.encode("cp1252", "replace").decode("cp1252")
    return "".join(ch if ch == "\n" or ord(ch) in glyphs else ("?" if ch.isprintable() else "") for ch in text)


def _markup(value: Any) -> str:
    return escape(_clean(value)).replace("\n", "<br/>")


@lru_cache
def _styles() -> Dict[str, ParagraphStyle]:
    regular, semibold, bold = _fonts()

    def style(name: str, size: float, leading: float, font: str = regular, color=INK, **extra) -> ParagraphStyle:
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading, textColor=color, **extra)

    return {
        "title": style("title", 21, 26, bold, NAVY),
        "subtitle": style("subtitle", 9.5, 13, regular, MUTED),
        "body": style("body", 8.8, 12.6),
        "small": style("small", 7.6, 10.4, regular, MUTED),
        "label": style("label", 7.4, 10, semibold, MUTED),
        "value": style("value", 8.8, 12, semibold),
        "head": style("head", 7.6, 10, semibold, NAVY),
        "sub": style("sub", 9.6, 13, bold, NAVY, spaceBefore=3, spaceAfter=3),
        "field": style("field", 7.8, 10.5, semibold, TEAL, spaceBefore=4, spaceAfter=1),
        "bullet": style("bullet", 8.8, 12.6, leftIndent=10, bulletIndent=1, spaceAfter=1.5),
        "card_label": style("card_label", 7, 9, semibold, MUTED),
        "card_value": style("card_value", 11, 14, bold, NAVY),
    }


def _p(value: Any, style: str = "body") -> Paragraph:
    return Paragraph(_markup(value), _styles()[style])


def _shown(value: Any, empty: str = "Not provided") -> str:
    return str(value).strip() if value not in (None, "") and str(value).strip() else empty


def _words(value: Any, empty: str = "Not provided") -> str:
    """'prefer_not_to_say' -> 'Prefer not to say'."""
    return _shown(value, empty).replace("_", " ").capitalize() if value else empty


def format_moment(value: Any) -> str:
    """Formats an ISO date or date-time. Date-times are shown in UTC."""
    if not value:
        return "Not recorded"
    text = str(value)
    try:
        if len(text) == 10:
            return datetime.date.fromisoformat(text).strftime("%d %b %Y")
        moment = datetime.datetime.fromisoformat(text.replace(" UTC", "+00:00").replace("Z", "+00:00"))
    except ValueError:
        return text
    if moment.tzinfo:
        moment = moment.astimezone(datetime.timezone.utc)
    return moment.strftime("%d %b %Y, %H:%M UTC")


def _percent(value: Any) -> str:
    score = max(0.0, min(100.0, float(value or 0) * 100))
    if score < 0.1:
        return "<0.1%"
    return ">99.9%" if score > 99.9 else f"{score:.1f}%"


# =============================================================================
# Building blocks
# =============================================================================


class _SectionHeading(Flowable):
    def __init__(self, number: int, title: str):
        super().__init__()
        self.number, self.title = number, title

    def wrap(self, available_width, available_height):
        self.width = available_width
        return available_width, 11 * mm

    def draw(self):
        _, _, bold = _fonts()
        c = self.canv
        c.setFillColor(NAVY)
        c.roundRect(0, 2.6 * mm, 6.4 * mm, 6.4 * mm, 1.6 * mm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont(bold, 8)
        c.drawCentredString(3.2 * mm, 4.7 * mm, str(self.number))
        c.setFillColor(NAVY)
        c.setFont(bold, 11.5)
        c.drawString(9.2 * mm, 4.4 * mm, _clean(self.title))
        c.setStrokeColor(LINE)
        c.setLineWidth(0.7)
        c.line(0, 0.8 * mm, self.width, 0.8 * mm)
        c.setStrokeColor(TEAL)
        c.setLineWidth(1.6)
        c.line(0, 0.8 * mm, 18 * mm, 0.8 * mm)


class _ScoreChart(Flowable):
    """Horizontal bars for the class scores, highest first."""

    ROW = 6.6 * mm

    def __init__(self, items: Sequence[Tuple[str, float]]):
        super().__init__()
        self.items = sorted(items, key=lambda item: item[1], reverse=True)

    def wrap(self, available_width, available_height):
        self.width = available_width
        return available_width, self.ROW * len(self.items)

    def draw(self):
        regular, semibold, _ = _fonts()
        c = self.canv
        label_width, value_width = 48 * mm, 18 * mm
        track = self.width - label_width - value_width
        for index, (name, score) in enumerate(self.items):
            y = self.ROW * (len(self.items) - index - 1)
            leading = index == 0
            c.setFillColor(INK)
            c.setFont(semibold if leading else regular, 8.4)
            c.drawString(0, y + 2.1 * mm, _clean(name))
            c.setFillColor(TINT)
            c.roundRect(label_width, y + 2 * mm, track, 2.8 * mm, 1.4 * mm, stroke=0, fill=1)
            filled = track * max(0.0, min(1.0, score))
            if filled > 0:
                c.setFillColor(TEAL if leading else colors.HexColor("#9DB4C2"))
                c.roundRect(label_width, y + 2 * mm, max(filled, 1.2 * mm), 2.8 * mm, min(1.4 * mm, max(filled, 1.2 * mm) / 2), stroke=0, fill=1)
            c.setFillColor(INK)
            c.setFont(semibold, 8.4)
            c.drawRightString(self.width, y + 2.1 * mm, _percent(score))


class _TierScale(Flowable):
    """The four triage tiers with the assigned one filled in."""

    def __init__(self, level: str):
        super().__init__()
        self.level = level

    def wrap(self, available_width, available_height):
        self.width = available_width
        return available_width, 11 * mm

    def draw(self):
        _, semibold, bold = _fonts()
        c = self.canv
        gap = 1.6 * mm
        segment = (self.width - 3 * gap) / 4
        for index, (key, label, color) in enumerate(RISK_TIERS):
            x = index * (segment + gap)
            active = key == self.level
            c.setFillColor(color if active else TINT)
            c.roundRect(x, 2 * mm, segment, 7 * mm, 1.8 * mm, stroke=0, fill=1)
            c.setFillColor(colors.white if active else MUTED)
            c.setFont(bold if active else semibold, 8.6)
            c.drawCentredString(x + segment / 2, 4.3 * mm, label.upper() if active else label)


def _banner(title: str, text: str, tone: str) -> Table:
    ink, fill = TONES[tone]
    rows = []
    if title:
        rows.append([Paragraph(_markup(title), ParagraphStyle("bt", parent=_styles()["value"], textColor=ink))])
    if text:
        rows.append([Paragraph(_markup(text), ParagraphStyle("bb", parent=_styles()["body"], textColor=ink))])
    table = Table(rows, colWidths=[CONTENT_WIDTH], splitInRow=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fill),
        ("LINEBEFORE", (0, 0), (0, -1), 3, ink),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
    ]))
    return table


def _fields(pairs: Sequence[Tuple[str, Any]], columns: int = 2) -> Table:
    """A grid of small label / value blocks."""
    cells = [[_p(label.upper(), "label"), _p(value, "value")] for label, value in pairs]
    while len(cells) % columns:
        cells.append("")
    rows = [cells[i:i + columns] for i in range(0, len(cells), columns)]
    table = Table(rows, colWidths=[CONTENT_WIDTH / columns] * columns, splitInRow=1)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    return table


def _grid(header: Sequence[str], rows: Sequence[Sequence[Any]], widths: Sequence[float]) -> Table:
    data = [[_p(h.upper(), "head") for h in header]] + [[_p(cell) for cell in row] for row in rows]
    table = Table(data, colWidths=[w * CONTENT_WIDTH for w in widths], repeatRows=1, splitInRow=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL_TINT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TINT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _bullets(items: Sequence[str]) -> List[Paragraph]:
    return [Paragraph(_markup(item), _styles()["bullet"], bulletText="•") for item in items]


def _long_field(label: str, value: Any) -> List[Any]:
    """Free text that may run over a page, so it is not boxed in a table."""
    heading = Paragraph(_markup(label.upper()), _styles()["field"])
    heading.keepWithNext = 1
    return [heading, _p(_shown(value, "Not recorded"))]


# =============================================================================
# Photographs
# =============================================================================

_ORIENTATIONS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


def _orientation(data: Optional[bytes]) -> int:
    try:
        return int(Image.open(io.BytesIO(data)).getexif().get(0x0112, 1))
    except Exception:
        return 1


def _picture(
    data: Optional[bytes],
    max_width: float,
    max_height: float,
    boxes: Sequence[Tuple[int, Dict[str, Any]]] = (),
    orientation: int = 1,
) -> Any:
    """
    A photograph scaled for the page, optionally with numbered detection boxes.
    Boxes are drawn on the stored pixels (the space the detector saw), then the
    camera orientation is applied so the photo appears upright.
    """
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
        image.thumbnail((IMAGE_MAX_PIXELS, IMAGE_MAX_PIXELS))
        if boxes:
            draw = ImageDraw.Draw(image)
            stroke = max(2, round(max(image.size) / 260))
            for number, box in boxes:
                bbox = box.get("bbox", {})
                x0, y0 = bbox.get("x_min", 0) * image.width, bbox.get("y_min", 0) * image.height
                x1, y1 = bbox.get("x_max", 0) * image.width, bbox.get("y_max", 0) * image.height
                if x1 <= x0 or y1 <= y0:
                    continue
                draw.rectangle([x0, y0, x1, y1], outline=(20, 210, 180), width=stroke)
                tag = stroke * 7
                draw.rectangle([x0, y0, x0 + tag, y0 + tag], fill=(0, 48, 96))
                try:
                    font = ImageFont.truetype(str(ASSETS / "fonts" / "PlusJakartaSans-700.ttf"), int(tag * 0.72))
                    draw.text((x0 + tag / 2, y0 + tag / 2), str(number), fill="white", font=font, anchor="mm")
                except Exception:
                    draw.text((x0 + stroke, y0 + stroke), str(number), fill="white")
        if orientation in _ORIENTATIONS:
            image = image.transpose(_ORIENTATIONS[orientation])
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=86, optimize=True)
        buffer.seek(0)
        scale = min(max_width / image.width, max_height / image.height)
        return RLImage(buffer, width=image.width * scale, height=image.height * scale)
    except Exception as exc:
        logger.warning("Report image could not be drawn: %s", type(exc).__name__)
        placeholder = Table([[_p("Image unavailable when this report was created.", "small")]], colWidths=[max_width])
        placeholder.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), TINT),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 24),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 24),
        ]))
        return placeholder


def _picture_row(cells: Sequence[Tuple[str, Any, str]]) -> Table:
    """Two captioned pictures side by side. Each cell is (title, picture, caption)."""
    width = CONTENT_WIDTH / 2
    columns = [[_p(title, "value"), Spacer(1, 3), picture, Spacer(1, 3), _p(caption, "small")] for title, picture, caption in cells]
    while len(columns) < 2:
        columns.append("")
    table = Table([columns], colWidths=[width, width])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


# =============================================================================
# Page frame
# =============================================================================


class _NumberedCanvas(canvas.Canvas):
    """Delays page output so every page can show 'Page X of Y'."""

    def __init__(self, *args, decorate, **kwargs):
        super().__init__(*args, **kwargs)
        self._decorate = decorate
        self._saved: List[Dict[str, Any]] = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self._decorate(self, total)
            super().showPage()
        super().save()


def _decorate(c: canvas.Canvas, total: int, snapshot: Dict[str, Any]) -> None:
    regular, semibold, bold = _fonts()
    reviewed = snapshot.get("review_status") == "reviewed"
    c.saveState()

    # Brand bar
    c.setFillColor(NAVY)
    c.rect(0, PAGE_HEIGHT - 2.4 * mm, PAGE_WIDTH * 0.72, 2.4 * mm, stroke=0, fill=1)
    c.setFillColor(TEAL)
    c.rect(PAGE_WIDTH * 0.72, PAGE_HEIGHT - 2.4 * mm, PAGE_WIDTH * 0.28, 2.4 * mm, stroke=0, fill=1)

    # Logo
    top = PAGE_HEIGHT - 7 * mm
    try:
        logo = ImageReader(str(LOGO_PATH))
        width_px, height_px = logo.getSize()
        height = 12 * mm
        c.drawImage(logo, MARGIN, top - height, width=height * width_px / height_px, height=height, mask="auto")
    except Exception as exc:
        logger.warning("Report logo unavailable: %s", exc)
        c.setFillColor(NAVY)
        c.setFont(bold, 16)
        c.drawString(MARGIN, top - 8 * mm, "OraVisionAI")

    right = PAGE_WIDTH - MARGIN
    c.setFillColor(NAVY)
    c.setFont(bold, 9)
    c.drawRightString(right, top - 3 * mm, _clean(snapshot.get("report_number", "")))
    c.setFillColor(MUTED)
    c.setFont(regular, 7.4)
    patient = snapshot.get("patient", {})
    name = f"{patient.get('first_name', '')} {patient.get('last_name', '')}".strip()
    c.drawRightString(right, top - 6.8 * mm, _clean(name)[:60])
    status = "DENTIST REVIEWED" if reviewed else "PRELIMINARY"
    ink, fill = TONES["green" if reviewed else "amber"]
    chip = pdfmetrics.stringWidth(status, bold, 6.8) + 5 * mm
    c.setFillColor(fill)
    c.roundRect(right - chip, top - 12.4 * mm, chip, 4.2 * mm, 2.1 * mm, stroke=0, fill=1)
    c.setFillColor(ink)
    c.setFont(bold, 6.8)
    c.drawCentredString(right - chip / 2, top - 11 * mm, status)

    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(MARGIN, PAGE_HEIGHT - 22 * mm, right, PAGE_HEIGHT - 22 * mm)

    # Footer
    c.line(MARGIN, 15 * mm, right, 15 * mm)
    c.setFillColor(INK)
    c.setFont(semibold, 7)
    c.drawString(MARGIN, 11.2 * mm, "CONFIDENTIAL: contains personal health information")
    c.setFillColor(MUTED)
    c.setFont(regular, 6.8)
    c.drawString(MARGIN, 7.6 * mm, "AI-assisted preliminary screening. Not a diagnosis. A licensed dentist must confirm findings.")
    c.drawRightString(right, 11.2 * mm, f"Page {c.getPageNumber()} of {total}")
    c.drawRightString(right, 7.6 * mm, f"Revision {snapshot.get('revision', 1)} · {format_moment(snapshot.get('generated_at'))}")
    c.restoreState()


# =============================================================================
# Renderer
# =============================================================================


class PDFReportRenderer:
    """Renders a report snapshot (see ReportService.build_report_snapshot) into PDF bytes."""

    # Increase when the layout changes so stored reports are rebuilt on next access.
    LAYOUT_VERSION = 2

    @classmethod
    def render_pdf(cls, snapshot: Dict[str, Any], images: Optional[Dict[str, bytes]] = None) -> bytes:
        """images maps a storage path from the snapshot to that file's bytes."""
        images = images or {}
        _fonts()
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=MARGIN - FRAME_PADDING,
            rightMargin=MARGIN - FRAME_PADDING,
            topMargin=26 * mm,
            bottomMargin=19 * mm,
            title=f"OraVisionAI Screening Report {snapshot.get('report_number', '')}".strip(),
            author="OraVisionAI",
            subject="AI-assisted oral health screening report",
            creator="OraVisionAI",
        )

        story: List[Any] = []
        cls._summary(story, snapshot)
        sections = [
            ("Patient details", cls._patient),
            ("Screening record", cls._screening),
            ("Medical and lifestyle background", cls._medical),
            ("Triage assessment", cls._risk),
            ("AI image analysis", cls._analysis),
            ("Photographs and detected regions", cls._photographs),
            ("Visual explanation of the AI result", cls._explanations),
            ("Dentist's clinical assessment", cls._dentist),
            ("Appointments linked to this screening", cls._appointments),
            ("Precautions and when to seek care", cls._precautions),
            ("About this report", cls._about),
        ]
        number = 0
        for title, builder in sections:
            body = builder(snapshot, images)
            if not body:
                continue
            number += 1
            first = body[0]._content if isinstance(body[0], KeepTogether) else [body[0]]
            story.append(KeepTogether([Spacer(1, 9), _SectionHeading(number, title), Spacer(1, 5), *first]))
            story += body[1:]

        decorate = partial(_decorate, snapshot=snapshot)
        doc.build(story, canvasmaker=partial(_NumberedCanvas, decorate=decorate))
        return buffer.getvalue()

    # ---- Summary ------------------------------------------------------------

    @staticmethod
    def _summary(story: List[Any], s: Dict[str, Any]) -> None:
        prediction = s.get("primary_prediction") or {}
        risk = s.get("risk_assessment") or {}
        level = str(risk.get("risk_level", "")).lower()
        status = {
            "reviewed": "Reviewed by a dentist",
            "in_progress": "Review in progress",
        }.get(s.get("review_status"), "Awaiting dentist review")

        story.append(_p(s.get("report_title") or "Oral Health AI Screening Report", "title"))
        story.append(_p("AI-assisted preliminary oral health screening with professional clinical oversight", "subtitle"))
        story.append(Spacer(1, 9))

        tier = next((item for item in RISK_TIERS if item[0] == level), None)
        cards = [
            ("LEADING AI FINDING", prediction.get("predicted_class") or "Not available", NAVY),
            ("MODEL SCORE", _percent(prediction.get("confidence")) if prediction else "Not available", NAVY),
            ("TRIAGE PRIORITY", tier[1] if tier else "Not assessed", tier[2] if tier else NAVY),
            ("CLINICAL REVIEW", status, NAVY),
        ]
        cells = [
            [
                _p(label, "card_label"),
                Spacer(1, 2),
                Paragraph(_markup(value), ParagraphStyle(f"card{i}", parent=_styles()["card_value"], textColor=color)),
            ]
            for i, (label, value, color) in enumerate(cards)
        ]
        table = Table([cells], colWidths=[w * CONTENT_WIDTH for w in (0.31, 0.2, 0.22, 0.27)])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), TINT),
            ("LINEAFTER", (0, 0), (-2, -1), 3, colors.white),
            ("LINEABOVE", (0, 0), (-1, 0), 1.6, TEAL),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(table)

        for item in s.get("precautions") or []:
            if item.get("urgent"):
                story += [Spacer(1, 7), _banner(f"Urgent: {item['condition_name']} flagged by screening", item["urgent"], "red")]

        story += [
            Spacer(1, 7),
            _banner(
                "Important",
                "This report supports preliminary screening only. It is not a medical diagnosis. The model score "
                "describes how the software ranked its seven categories; it is not the chance that a person has a disease.",
                "amber",
            ),
        ]

    # ---- Sections -----------------------------------------------------------

    @staticmethod
    def _patient(s: Dict[str, Any], images) -> List[Any]:
        p = s.get("patient") or {}
        if not p:
            return []
        name = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()
        age = p.get("age_at_screening")
        contact = " · ".join(str(v) for v in (p.get("emergency_contact_name"), p.get("emergency_contact_phone")) if v)
        return [_fields([
            ("Full name", _shown(name)),
            ("Patient ID", _shown(p.get("id"))),
            ("Date of birth", format_moment(p.get("date_of_birth")) if p.get("date_of_birth") else "Not provided"),
            ("Age at screening", f"{age} years" if age is not None else "Not provided"),
            ("Gender", _words(p.get("gender"))),
            ("Phone", _shown(p.get("phone_number"))),
            ("Email", _shown(p.get("email"))),
            ("Address", _shown(p.get("address"))),
            ("Emergency contact", _shown(contact)),
        ])]

    @staticmethod
    def _screening(s: Dict[str, Any], images) -> List[Any]:
        screening = s.get("screening") or {}
        generated_by = s.get("generated_by") or {}
        issued = f"{generated_by.get('name')} ({generated_by.get('role')})" if generated_by.get("name") else "OraVisionAI"
        return [
            _fields([
                ("Screening ID", _shown(screening.get("id"))),
                ("Recorded", format_moment(s.get("screening_date"))),
                ("Status", _words(s.get("screening_status"))),
                ("Photographs", s.get("total_images", 0)),
                ("Report number", _shown(s.get("report_number"))),
                ("Report issued by", issued),
            ]),
            *_long_field("Patient's own description", screening.get("clinical_notes") or "No notes were entered."),
        ]

    @staticmethod
    def _medical(s: Dict[str, Any], images) -> List[Any]:
        profile = s.get("medical_profile")
        if not profile:
            return [_p("The patient had not provided a medical profile when this report was created.", "small")]

        def listed(key: str) -> str:
            values = [
                ", ".join(str(v) for v in item.values() if v) if isinstance(item, dict) else str(item)
                for item in profile.get(key) or []
            ]
            return "; ".join(v for v in values if v) or "None reported"

        allergies = listed("allergies")
        body: List[Any] = []
        if allergies != "None reported":
            body += [_banner("Allergies reported", allergies, "red"), Spacer(1, 5)]
        betel = profile.get("betel_quid_user")
        body.append(_grid(
            ["Topic", "Reported by the patient"],
            [
                ["Medical history", listed("medical_history")],
                ["Dental history", listed("dental_history")],
                ["Allergies", allergies],
                ["Current medications", listed("current_medications")],
                ["Smoking", _words(profile.get("smoking_status"))],
                ["Alcohol", _words(profile.get("alcohol_consumption"))],
                ["Betel quid, paan or gutka", "Not provided" if betel is None else ("Yes" if betel else "No")],
            ],
            [0.3, 0.7],
        ))
        if profile.get("additional_notes"):
            body += _long_field("Additional notes", profile["additional_notes"])
        body.append(_p("Self-reported by the patient and not independently verified.", "small"))
        return body

    @staticmethod
    def _risk(s: Dict[str, Any], images) -> List[Any]:
        risk = s.get("risk_assessment")
        if not risk:
            return [_p("A triage assessment had not been generated when this report was created.", "small")]
        level = str(risk.get("risk_level", "")).lower()
        body: List[Any] = [
            _TierScale(level),
            *_long_field("Summary", risk.get("summary")),
            Spacer(1, 4),
            _banner("Recommended action", _shown(risk.get("recommended_action"), "Not recorded"),
                    "red" if level == "critical" else "teal"),
        ]
        factors = [
            [factor.get("category", ""), factor.get("observation", "")]
            for factor in risk.get("contributing_factors") or []
            if isinstance(factor, dict)
        ]
        if factors:
            body += [Spacer(1, 6), _grid(["Factor considered", "Observation"], factors, [0.28, 0.72])]
        body.append(_p("The tier is a rule-based priority for follow-up, not a calculated risk of disease.", "small"))
        return body

    @staticmethod
    def _analysis(s: Dict[str, Any], images) -> List[Any]:
        prediction = s.get("primary_prediction")
        if not prediction:
            return [_p("No AI classification was available for this screening.", "small")]
        model = prediction.get("model") or {}
        detector = s.get("detector") or {}
        latency = prediction.get("inference_duration_ms")
        body: List[Any] = [_fields([
            ("Leading category", prediction.get("predicted_class", "Not available")),
            ("Model score", _percent(prediction.get("confidence"))),
            ("Classification model", " ".join(
                v for v in (model.get("name") or prediction.get("model_name"), model.get("version") or prediction.get("model_version")) if v
            ) or "Not recorded"),
            ("Architecture and input", " · ".join(v for v in (model.get("architecture"), model.get("input_shape")) if v) or "Not recorded"),
            ("Regions marked by detector", " · ".join(v for v in (
                str(len(s.get("detections") or [])) if s.get("detections") else "None",
                " ".join(v for v in (detector.get("name"), detector.get("version")) if v),
            ) if v)),
            ("Analysis time", f"{latency} ms" if latency is not None else "Not recorded"),
        ])]
        scores = [(p.get("class_name", ""), float(p.get("probability", 0))) for p in prediction.get("probabilities") or []]
        if scores:
            body.append(KeepTogether([
                Paragraph("Scores for all seven categories", _styles()["sub"]),
                _ScoreChart(scores),
                Spacer(1, 3),
                _p("The classifier always chooses among these seven conditions. It has no 'healthy' category, so a "
                   "normal mouth is still given one of them.", "small"),
            ]))
        return body

    @staticmethod
    def _photographs(s: Dict[str, Any], images: Dict[str, bytes]) -> List[Any]:
        records = s.get("images") or []
        detections = s.get("detections") or []
        predictions = {p.get("image_id"): p for p in s.get("predictions") or []}
        body: List[Any] = []
        for index, record in enumerate(records, start=1):
            data = images.get(record.get("storage_path"))
            found = [d for d in detections if d.get("image_id") in (record.get("id"), None)]
            numbered = list(enumerate(found, start=1))
            orientation = _orientation(data)
            half = CONTENT_WIDTH / 2 - 10
            size = " × ".join(str(v) for v in (record.get("width"), record.get("height")) if v)
            weight = record.get("size_bytes")
            details = " · ".join(v for v in (
                record.get("file_name"),
                f"{size} px" if size else "",
                f"{weight / 1024:.0f} KB" if weight else "",
                f"uploaded {format_moment(record.get('uploaded_at'))}" if record.get("uploaded_at") else "",
            ) if v)
            original = _picture(data, half, 66 * mm, orientation=orientation)
            if numbered:
                pictures = [
                    ("Original photograph", original, "As uploaded by the patient."),
                    ("Detected regions", _picture(data, half, 66 * mm, boxes=numbered, orientation=orientation),
                     f"{len(found)} region(s) marked by the detector."),
                ]
            else:
                pictures = [("Original photograph", original,
                             "As uploaded by the patient. The detector marked no regions on it.")]
            block: List[Any] = [
                Paragraph(_markup(f"Photograph {index} of {len(records)}"), _styles()["sub"]),
                _picture_row(pictures),
                _p(details, "small"),
            ]
            if record.get("sha256"):
                block.append(_p(f"File fingerprint (SHA-256): {record['sha256']}", "small"))
            own = predictions.get(record.get("id"))
            if own and len(records) > 1:
                block.append(_p(f"Result for this photograph: {own.get('predicted_class')} ({_percent(own.get('confidence'))})"))
            body.append(KeepTogether(block))
            if numbered:
                rows = []
                for number, detection in numbered:
                    box = detection.get("bbox", {})
                    rows.append([
                        str(number),
                        _percent(detection.get("confidence")),
                        f"{box.get('x_min', 0) * 100:.0f}% to {box.get('x_max', 0) * 100:.0f}%",
                        f"{box.get('y_min', 0) * 100:.0f}% to {box.get('y_max', 0) * 100:.0f}%",
                    ])
                body += [Spacer(1, 5), _grid(["Region", "Detector score", "Across (stored image)", "Down (stored image)"],
                                             rows, [0.14, 0.22, 0.32, 0.32])]
        if body:
            body.append(_p("A marked region shows where the detector found something to look at. It is not a measured "
                           "lesion margin.", "small"))
        return body or [_p("No photographs were available for this screening.", "small")]

    @staticmethod
    def _explanations(s: Dict[str, Any], images: Dict[str, bytes]) -> List[Any]:
        results = sorted(s.get("xai_results") or [], key=lambda x: not x.get("is_primary_user_facing"))
        if not results:
            return [_p("No visual explanation had been generated when this report was created.", "small")]
        orientations = {r.get("id"): _orientation(images.get(r.get("storage_path"))) for r in s.get("images") or []}
        cells = []
        for result in results:
            name, meaning = XAI_METHODS.get(result.get("method"), (_words(result.get("method")), ""))
            layer = result.get("target_layer")
            caption = meaning + (f" Layer: {layer}." if layer else "")
            picture = _picture(
                images.get(result.get("overlay_image_storage_path")), CONTENT_WIDTH / 2 - 10, 62 * mm,
                orientation=orientations.get(result.get("image_id"), 1),
            )
            cells.append((name, picture, caption))
        body: List[Any] = [_picture_row(cells[i:i + 2]) for i in range(0, len(cells), 2)]
        body.append(_p("Warmer colours mark pixels that influenced the model's score most. They do not outline disease "
                       "or show how certain a finding is.", "small"))
        return body

    @staticmethod
    def _dentist(s: Dict[str, Any], images) -> List[Any]:
        assessments = [a for a in s.get("dentist_assessments") or [] if a.get("is_finalized")]
        if not assessments:
            waiting = ("A dentist's review has been started but not yet finalized. Unfinished notes are not included."
                       if s.get("review_status") == "in_progress"
                       else "No dentist has reviewed this screening yet. This report contains AI-assisted findings only.")
            return [_banner("Awaiting clinical review", waiting, "amber")]

        body: List[Any] = []
        for assessment in assessments:
            dentist = assessment.get("dentist") or {}
            referral = "Not required"
            if assessment.get("referral_needed"):
                referral = f"Required: {assessment.get('referral_specialty') or 'specialty not stated'}"
            signature = Table(
                [["", ""], [_p("Dentist's signature and stamp", "small"), _p("Date", "small")]],
                colWidths=[CONTENT_WIDTH * 0.62, CONTENT_WIDTH * 0.38],
                rowHeights=[13 * mm, None],
            )
            signature.setStyle(TableStyle([
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]))
            body += [
                _fields([
                    ("Reviewing dentist", _shown(dentist.get("name"), "Not recorded")),
                    ("Specialization", _shown(dentist.get("specialization"), "Not recorded")),
                    ("Licence number", _shown(dentist.get("license_number"), "Not recorded")),
                    ("Clinic", _shown(" · ".join(
                        v for v in (dentist.get("clinic_name"), dentist.get("clinic_address")) if v), "Not recorded")),
                ]),
                *_long_field("Clinical observations", assessment.get("clinical_observations")),
                *_long_field("Diagnosis notes", assessment.get("diagnosis_notes")),
                *_long_field("Treatment recommendation", assessment.get("treatment_recommendation")),
                *_long_field("Specialist referral", referral),
                Spacer(1, 5),
                KeepTogether([
                    _banner("", f"Finalized in OraVisionAI on {format_moment(assessment.get('finalized_at'))}.", "green"),
                    signature,
                ]),
                Spacer(1, 6),
            ]
        return body

    @staticmethod
    def _appointments(s: Dict[str, Any], images) -> List[Any]:
        rows = [
            [
                format_moment(a.get("scheduled_start")),
                _shown(a.get("dentist_name"), "Not recorded"),
                _words(a.get("appointment_type")),
                _words(a.get("status")),
            ]
            for a in s.get("appointments") or []
        ]
        return [_grid(["Scheduled", "Dentist", "Type", "Status"], rows, [0.3, 0.28, 0.24, 0.18])] if rows else []

    @staticmethod
    def _precautions(s: Dict[str, Any], images) -> List[Any]:
        items = s.get("precautions") or []
        if not items:
            return []
        body: List[Any] = []
        for item in items:
            body.append(Paragraph(_markup(f"For the screening finding: {item.get('condition_name')}"), _styles()["sub"]))
            body += _bullets(item.get("precautions") or [])
            if item.get("see_a_dentist"):
                body.append(Paragraph("SEE A DENTIST IF", _styles()["field"]))
                body += _bullets(item["see_a_dentist"])
            if item.get("emergency"):
                body += [Spacer(1, 4), _banner(
                    "Get emergency help if", "\n".join(f"• {line}" for line in item["emergency"]), "red")]
        general = items[0].get("general") or []
        if general:
            body.append(Paragraph("ALWAYS", _styles()["field"]))
            body += _bullets(general)
        return body

    @staticmethod
    def _about(s: Dict[str, Any], images) -> List[Any]:
        return [
            Paragraph("How this report was produced", _styles()["sub"]),
            *_bullets([
                "An image classification model scores each photograph against seven oral conditions.",
                "A separate detection model marks regions of the photograph. It works independently of the classifier.",
                "A rule-based engine sets the follow-up priority from the AI category and the reported background.",
                "Only a dentist's finalized assessment represents professional clinical opinion.",
            ]),
            Paragraph("Limitations", _styles()["sub"]),
            *_bullets([
                "The software has not been approved as a medical device or clinically validated for diagnosis.",
                "Results depend on photograph quality, lighting, focus and angle, and can be wrong in either direction.",
                "Conditions outside the seven trained categories cannot be recognised.",
                "A reassuring result does not rule out disease. Seek care for any sore or change that persists.",
            ]),
            Spacer(1, 6),
            _p(f"Report {s.get('report_number', '')}, revision {s.get('revision', 1)}, generated "
               f"{format_moment(s.get('generated_at'))}. A newer revision replaces this one when clinical results "
               "or a dentist's assessment change.", "small"),
            _p("End of report.", "small"),
        ]
