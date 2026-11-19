"""Shooting-script PDF: screenplay layout with scene numbers, revision header and change marks."""
from __future__ import annotations

import io
import os
import textwrap
from datetime import datetime
from typing import Any

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.services.shooting_script import TINTS, color_base

PAGE_W, PAGE_H = 612, 792
TOP, LEADING, CAPACITY = 72, 12, 54  # 1 inch top margin, 12pt lines, 54 lines per page
TEXT_RIGHT = 540
NUM_LEFT_X, NUM_RIGHT_X, MARK_X = 72, 545, 590

STYLE: dict[str, dict[str, Any]] = {
    "scene_heading": {"x": 108, "width": 60, "align": "l", "upper": True},
    "action": {"x": 108, "width": 60, "align": "l", "upper": False},
    "character": {"x": 266, "width": 35, "align": "l", "upper": True},
    "parenthetical": {"x": 223, "width": 25, "align": "l", "upper": False},
    "dialogue": {"x": 180, "width": 35, "align": "l", "upper": False},
    "transition": {"x": TEXT_RIGHT, "width": 40, "align": "r", "upper": True},
    "centered_text": {"x": 324, "width": 60, "align": "c", "upper": False},
    "shot": {"x": 108, "width": 60, "align": "l", "upper": True},
}

_FONT: str | None = None


def _font() -> str:
    """A monospaced TrueType font that supports accented letters; falls back to plain Courier."""
    global _FONT
    if _FONT:
        return _FONT
    candidates = [
        os.environ.get("SCRIPT_FONT_PATH", ""),
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
        "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("ScriptMono", path))
                _FONT = "ScriptMono"
                return _FONT
            except Exception:
                continue
    _FONT = "Courier"
    return _FONT


def _lines(element: dict[str, Any]) -> list[dict[str, Any]]:
    kind = element.get("type", "")
    style = STYLE.get(kind)
    text = str(element.get("text") or "").strip()
    if style is None or not text:
        return []
    if kind == "parenthetical" and not text.startswith("("):
        text = f"({text})"
    if style["upper"]:
        text = text.upper()
    wrapped: list[str] = []
    for paragraph in text.split("\n"):
        wrapped.extend(textwrap.wrap(paragraph, style["width"]) or [""])
    number = element.get("scene_number") if kind == "scene_heading" else None
    return [
        {
            "text": line,
            "x": style["x"],
            "align": style["align"],
            "changed": bool(element.get("changed")),
            "num": number if i == 0 else None,
        }
        for i, line in enumerate(wrapped)
    ]


def layout(elements: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Place elements on pages (54 lines each). Headings are never stranded at the page bottom."""
    pages: list[list[dict[str, Any]]] = [[]]
    cursor = 0

    def new_page() -> None:
        nonlocal cursor
        pages.append([])
        cursor = 0

    def put(lines: list[dict[str, Any]], blank_before: bool, atomic: bool, keep_next: int = 0) -> None:
        nonlocal cursor
        queue = list(lines)
        first = True
        while queue:
            blank = 1 if (cursor > 0 and blank_before and first) else 0
            remaining = CAPACITY - cursor
            need = blank + len(queue) + (keep_next if first else 0)
            if need <= remaining:
                cursor += blank
                for line in queue:
                    pages[-1].append({**line, "line": cursor})
                    cursor += 1
                return
            if atomic and cursor > 0 and len(queue) + keep_next <= CAPACITY:
                new_page()
                continue
            room = remaining - blank
            if room < 2 and cursor > 0:
                new_page()
                continue
            room = max(1, min(room, len(queue)))
            cursor += blank
            for line in queue[:room]:
                pages[-1].append({**line, "line": cursor})
                cursor += 1
            queue = queue[room:]
            first = False
            if queue:
                new_page()

    index, total = 0, len(elements)
    while index < total:
        element = elements[index]
        kind = element.get("type")
        if kind == "page_break":
            if cursor > 0:
                new_page()
            index += 1
            continue
        if kind == "character":
            unit = _lines(element)
            index += 1
            while index < total and elements[index].get("type") in ("parenthetical", "dialogue"):
                unit += _lines(elements[index])
                index += 1
            if unit:
                put(unit, True, True)
            continue
        lines = _lines(element)
        if lines:
            put(lines, True, kind != "action", 3 if kind == "scene_heading" else 0)
        index += 1

    cleaned = [page for page in pages if page]
    return cleaned or [[]]


def render_pdf(
    elements: list[dict[str, Any]],
    title_page: dict[str, Any],
    project_title: str,
    revision_number: int,
    color: str,
    created_at: datetime | None,
    revised_only: bool = False,
) -> bytes:
    font = _font()
    numbered = list(enumerate(layout(elements), start=1))
    if revised_only and revision_number > 0:
        numbered = [(n, p) for n, p in numbered if any(item["changed"] for item in p)]
    date_text = created_at.strftime("%d %b %Y") if isinstance(created_at, datetime) else ""
    tint = TINTS.get(color_base(color), (1.0, 1.0, 1.0))
    stamp = f"{color.upper()} REVISION {date_text}" if revision_number > 0 else f"LOCKED {date_text}"

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(PAGE_W, PAGE_H))
    pdf.setTitle(f"{project_title} - {color} revision {revision_number}")

    def background() -> None:
        if tint != (1.0, 1.0, 1.0):
            pdf.setFillColorRGB(*tint)
            pdf.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        pdf.setFillColorRGB(0, 0, 0)

    if not revised_only:
        background()
        pdf.setFont(font, 12)
        y = PAGE_H * 0.62
        title = (title_page.get("title") or project_title or "Untitled").upper()
        for line in textwrap.wrap(title, 40) or [""]:
            pdf.drawCentredString(PAGE_W / 2, y, line)
            y -= LEADING
        y -= LEADING * 2
        pdf.drawCentredString(PAGE_W / 2, y, str(title_page.get("credit") or "Written by"))
        y -= LEADING * 2
        pdf.drawCentredString(PAGE_W / 2, y, str(title_page.get("author") or ""))
        contact: list[str] = []
        for key in ("contact", "email", "phone", "address", "draft_date", "registration"):
            value = str(title_page.get(key) or "").strip()
            if value:
                contact.extend(value.split("\n"))
        y = 110 + LEADING * len(contact)
        for line in contact:
            pdf.drawString(108, y, line)
            y -= LEADING
        pdf.setFont(font, 8)
        pdf.drawRightString(TEXT_RIGHT, 60, f"Shooting script - {stamp}")
        pdf.showPage()

    if not numbered:
        background()
        pdf.setFont(font, 12)
        pdf.drawString(108, PAGE_H - 108, "No revised pages in this revision.")
        pdf.showPage()

    for number, items in numbered:
        background()
        pdf.setFont(font, 8)
        pdf.drawRightString(TEXT_RIGHT, PAGE_H - 24, stamp)
        pdf.setFont(font, 12)
        if number >= 2:
            pdf.drawRightString(TEXT_RIGHT, PAGE_H - 40, f"{number}.")
        for item in items:
            y = PAGE_H - TOP - (item["line"] + 1) * LEADING + 3
            if item["align"] == "r":
                pdf.drawRightString(item["x"], y, item["text"])
            elif item["align"] == "c":
                pdf.drawCentredString(item["x"], y, item["text"])
            else:
                pdf.drawString(item["x"], y, item["text"])
            if item["num"]:
                pdf.drawString(NUM_LEFT_X, y, item["num"])
                pdf.drawString(NUM_RIGHT_X, y, item["num"])
            if item["changed"]:
                pdf.drawString(MARK_X, y, "*")
        pdf.showPage()

    pdf.save()
    return buffer.getvalue()
