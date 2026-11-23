"""PDF builders for the production package. Data in, PDF bytes out."""
from __future__ import annotations

import io
import os
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

_FONTS: tuple[str, str] | None = None


def fonts() -> tuple[str, str]:
    """Regular and bold font names; a TrueType font when available so accented letters print."""
    global _FONTS
    if _FONTS:
        return _FONTS
    pairs = [
        (os.environ.get("PACKAGE_FONT_PATH", ""), os.environ.get("PACKAGE_FONT_BOLD_PATH", "")),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for regular, bold in pairs:
        if regular and os.path.exists(regular):
            try:
                pdfmetrics.registerFont(TTFont("PkgSans", regular))
                bold_name = "PkgSans"
                if bold and os.path.exists(bold):
                    pdfmetrics.registerFont(TTFont("PkgSans-Bold", bold))
                    bold_name = "PkgSans-Bold"
                _FONTS = ("PkgSans", bold_name)
                return _FONTS
            except Exception:
                continue
    _FONTS = ("Helvetica", "Helvetica-Bold")
    return _FONTS


def _styles() -> dict[str, ParagraphStyle]:
    regular, bold = fonts()
    return {
        "title": ParagraphStyle("title", fontName=bold, fontSize=18, leading=22, spaceAfter=4),
        "sub": ParagraphStyle("sub", fontName=regular, fontSize=9, leading=12, textColor=colors.grey, spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName=bold, fontSize=12, leading=15, spaceBefore=10, spaceAfter=4),
        "cell": ParagraphStyle("cell", fontName=regular, fontSize=8.5, leading=10.5),
        "label": ParagraphStyle("label", fontName=bold, fontSize=8.5, leading=10.5),
        "head": ParagraphStyle("head", fontName=bold, fontSize=8.5, leading=10.5, textColor=colors.white),
        "note": ParagraphStyle("note", fontName=regular, fontSize=8.5, leading=11, textColor=colors.HexColor("#444444")),
        "body": ParagraphStyle("body", fontName=regular, fontSize=10, leading=13),
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    value = escape(str(text if text is not None else "")).replace("\n", "<br/>")
    return Paragraph(value, style)


def _footer(title: str):
    regular, _bold = fonts()

    def draw(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(regular, 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(0.6 * inch, 0.4 * inch, title[:90])
        canvas.drawRightString(doc.pagesize[0] - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
        canvas.restoreState()

    return draw


def tables_pdf(title: str, subtitle: str, sections: list[dict[str, Any]], landscape_mode: bool = True) -> bytes:
    """Sections: {heading, note, headers, rows, weights, page_break_before}."""
    buffer = io.BytesIO()
    page = landscape(letter) if landscape_mode else letter
    doc = SimpleDocTemplate(
        buffer, pagesize=page, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
        topMargin=0.6 * inch, bottomMargin=0.7 * inch, title=title,
    )
    st = _styles()
    width = page[0] - 1.2 * inch
    story: list[Any] = [_p(title, st["title"]), _p(subtitle, st["sub"])]
    for index, section in enumerate(sections):
        if section.get("page_break_before") and index > 0:
            story.append(PageBreak())
        if section.get("heading"):
            story.append(_p(section["heading"], st["h2"]))
        if section.get("note"):
            story.append(_p(section["note"], st["note"]))
            story.append(Spacer(1, 4))
        headers = section.get("headers") or []
        rows = section.get("rows") or []
        if headers and rows:
            weights = section.get("weights") or [1] * len(headers)
            total = float(sum(weights))
            col_widths = [width * w / total for w in weights]
            data = [[_p(h, st["head"]) for h in headers]]
            for row in rows:
                cells = list(row) + [""] * (len(headers) - len(row))
                data.append([_p(c, st["cell"]) for c in cells[: len(headers)]])
            table = Table(data, colWidths=col_widths, repeatRows=1)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2a44")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f5f8")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(table)
        elif headers:
            story.append(_p("Nothing to list.", st["note"]))
        story.append(Spacer(1, 8))
    footer = _footer(title)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


class FitImage(Flowable):
    """Draws an image scaled to fit inside max_w x max_h, keeping its proportions."""

    def __init__(self, data: bytes, max_w: float, max_h: float) -> None:
        super().__init__()
        width, height = ImageReader(io.BytesIO(data)).getSize()
        scale = min(max_w / width, max_h / height)
        self.w, self.h, self._data = width * scale, height * scale, data

    def wrap(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        return self.w, self.h

    def draw(self) -> None:
        self.canv.drawImage(ImageReader(io.BytesIO(self._data)), 0, 0, self.w, self.h)


def prepare_image(path: Any, max_side: int = 1400) -> bytes | None:
    """Shrinks an image to a reasonable JPEG so the storyboard PDF stays a sensible size."""
    try:
        from PIL import Image as PILImage
    except ImportError:
        return None
    try:
        with PILImage.open(path) as source:
            source.draft("RGB", (max_side, max_side))
            source.load()
            if source.mode in ("RGBA", "LA", "P"):
                rgba = source.convert("RGBA")
                image = PILImage.new("RGB", rgba.size, "white")
                image.paste(rgba, mask=rgba.split()[-1])
            else:
                image = source.convert("RGB")
        image.thumbnail((max_side, max_side))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=82, optimize=True)
        return buffer.getvalue()
    except Exception:
        return None


STORYBOARD_FIELDS = [
    ("Camera framing", "camera_framing"), ("What we see", "visual_description"),
    ("Characters and positions", "character_positioning"), ("Environment", "environment"),
    ("Lighting", "lighting"), ("Action", "action"), ("Dialogue / audio", "audio_ref"),
    ("Director's note", "directors_note"),
]


def storyboard_pdf(title: str, subtitle: str, frames: list[dict[str, Any]]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
        topMargin=0.6 * inch, bottomMargin=0.7 * inch, title=title,
    )
    st = _styles()
    width = letter[0] - 1.2 * inch
    story: list[Any] = [_p(title, st["title"]), _p(subtitle, st["sub"])]
    if not frames:
        story.append(_p("No frames yet.", st["body"]))
    for index, frame in enumerate(frames, start=1):
        head = f"Frame {index}"
        if frame.get("scene_ref"):
            head += f" | Scene {frame['scene_ref']}"
        head += f" | {frame.get('status') or 'draft'}"
        block: list[Any] = [_p(head, st["h2"])]
        if frame.get("image"):
            try:
                block.append(FitImage(frame["image"], width * 0.9, 3.4 * inch))
            except Exception:
                block.append(_p("(The image could not be placed.)", st["note"]))
        else:
            block.append(_p(frame.get("image_note") or "(No image yet.)", st["note"]))
        rows = [
            [_p(label, st["label"]), _p(frame.get(key), st["cell"])]
            for label, key in STORYBOARD_FIELDS
            if str(frame.get(key) or "").strip()
        ]
        if rows:
            table = Table(rows, colWidths=[1.6 * inch, width - 1.6 * inch])
            table.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cccccc")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            block.append(table)
        block.append(Spacer(1, 10))
        story.append(KeepTogether(block))
    footer = _footer(title)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
