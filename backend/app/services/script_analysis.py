"""Scene, cast and location facts worked out from the script elements (no database, no AI)."""
from __future__ import annotations

import re
from typing import Any

from app.services.script_pdf import CAPACITY, layout
from app.services.shot_suggestions import clean_name, parse_heading

NIGHT_WORDS = ("NIGHT", "EVENING")
DAY_WORDS = ("DAY", "MORNING", "AFTERNOON", "NOON")
EDGE_WORDS = ("DAWN", "DUSK", "SUNSET", "SUNRISE")


def interior_exterior(heading: str) -> str:
    text = heading.strip()
    if re.match(r"^(INT\.?\s*/\s*EXT|EXT\.?\s*/\s*INT|I\s*/\s*E)\b", text, re.I):
        return "INT/EXT"
    if re.match(r"^EXT", text, re.I):
        return "EXT"
    if re.match(r"^INT", text, re.I):
        return "INT"
    return ""


def day_night(time: str) -> str:
    value = time.upper()
    if any(word in value for word in NIGHT_WORDS):
        return "Night"
    if any(word in value for word in DAY_WORDS):
        return "Day"
    if any(word in value for word in EDGE_WORDS):
        return "Dawn/Dusk"
    return ""


def eighths_text(eighths: int) -> str:
    whole, rest = divmod(max(0, int(eighths)), 8)
    if whole and rest:
        return f"{whole} {rest}/8"
    return str(whole) if whole else f"{rest}/8"


def analyse_script(elements: list[dict[str, Any]]) -> dict[str, Any]:
    pages = layout(elements)
    omitted_refs = {
        str(e.get("scene_number") or "")
        for e in elements
        if e.get("type") == "scene_heading" and e.get("omitted")
    }

    boundaries: list[tuple[str, int, int]] = []  # (scene ref, global line position, page number)
    last_pos = 0
    for page_index, items in enumerate(pages):
        for item in items:
            pos = page_index * CAPACITY + item["line"]
            last_pos = max(last_pos, pos + 1)
            if item.get("num"):
                boundaries.append((str(item["num"]), pos, page_index + 1))

    lengths: dict[str, tuple[int, int]] = {}
    for i, (ref, pos, page_no) in enumerate(boundaries):
        end = boundaries[i + 1][1] if i + 1 < len(boundaries) else last_pos
        span = max(1, end - pos)
        lengths[ref] = (page_no, max(1, round(span / (CAPACITY / 8))))

    scenes: list[dict[str, Any]] = []
    cast: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    last_speaker: str | None = None

    for element in elements:
        kind = element.get("type")
        text = str(element.get("text") or "")
        if kind == "scene_heading":
            last_speaker = None
            ref = str(element.get("scene_number") or "")
            if element.get("omitted") or ref in omitted_refs:
                current = None
                continue
            _is_ext, location, time = parse_heading(text)
            page, eighths = lengths.get(ref, (None, 1))
            current = {
                "ref": ref, "heading": text, "ie": interior_exterior(text), "location": location,
                "time": time, "day_night": day_night(time), "speakers": [], "dialogue_lines": 0,
                "page": page, "eighths": eighths,
            }
            scenes.append(current)
            continue
        if current is None:
            continue
        if kind == "character":
            name = clean_name(text)
            if not name:
                last_speaker = None
                continue
            entry = cast.setdefault(name, {"name": name, "scenes": [], "lines": 0})
            if current["ref"] not in entry["scenes"]:
                entry["scenes"].append(current["ref"])
            if name not in current["speakers"]:
                current["speakers"].append(name)
            last_speaker = name
        elif kind == "dialogue":
            current["dialogue_lines"] += 1
            if last_speaker:
                cast[last_speaker]["lines"] += 1
        elif kind == "action":
            last_speaker = None

    cast_list = [{"id": index, **entry} for index, entry in enumerate(cast.values(), start=1)]

    places: dict[str, dict[str, Any]] = {}
    for scene in scenes:
        key = scene["location"] or "UNKNOWN"
        place = places.setdefault(
            key, {"location": key, "ie": [], "scenes": [], "day": 0, "night": 0, "eighths": 0}
        )
        if scene["ie"] and scene["ie"] not in place["ie"]:
            place["ie"].append(scene["ie"])
        place["scenes"].append(scene["ref"])
        place["day"] += 1 if scene["day_night"] == "Day" else 0
        place["night"] += 1 if scene["day_night"] == "Night" else 0
        place["eighths"] += scene["eighths"]

    return {
        "scenes": scenes,
        "cast": cast_list,
        "locations": list(places.values()),
        "page_count": len(pages),
        "total_eighths": sum(scene["eighths"] for scene in scenes),
    }
