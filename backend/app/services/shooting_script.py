"""Pure shooting-script logic: scene numbers, revision colours and changed-line tracking."""
from __future__ import annotations

import re
import string
from itertools import product
from typing import Any, Iterator

COLORS = ["White", "Blue", "Pink", "Yellow", "Green", "Goldenrod", "Buff", "Salmon", "Cherry"]
ORDINALS = ["", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth"]
TINTS = {
    "White": (1.0, 1.0, 1.0),
    "Blue": (0.80, 0.89, 1.0),
    "Pink": (1.0, 0.84, 0.89),
    "Yellow": (1.0, 0.98, 0.72),
    "Green": (0.82, 0.95, 0.82),
    "Goldenrod": (0.95, 0.85, 0.55),
    "Buff": (0.96, 0.91, 0.78),
    "Salmon": (1.0, 0.80, 0.72),
    "Cherry": (0.95, 0.65, 0.69),
}


def revision_color(number: int) -> str:
    base = COLORS[number % len(COLORS)]
    cycle = number // len(COLORS)
    if cycle == 0:
        return base
    prefix = ORDINALS[cycle] if cycle < len(ORDINALS) else f"{cycle + 1}th"
    return f"{prefix} {base}"


def color_base(name: str) -> str:
    return name.split()[-1] if name else "White"


def _letters() -> Iterator[str]:
    yield from string.ascii_uppercase
    for first, second in product(string.ascii_uppercase, repeat=2):
        yield first + second


def next_scene_label(previous: str | None, used: set[str]) -> str:
    """Label for a scene inserted after `previous`: 24 -> 24A, 24A -> 24B, before scene 1 -> A1."""
    if previous is None:
        for letters in _letters():
            if f"{letters}1" not in used:
                return f"{letters}1"
    prefixed = re.match(r"^([A-Z]+)(\d+)$", previous)
    if prefixed:
        for letters in _letters():
            candidate = f"{letters}{prefixed.group(2)}"
            if candidate not in used:
                return candidate
    digits = re.match(r"^(\d+)", previous or "")
    base = digits.group(1) if digits else "1"
    for letters in _letters():
        candidate = f"{base}{letters}"
        if candidate not in used:
            return candidate
    return f"{base}Z"


def _clean(element: dict[str, Any], index: int) -> dict[str, Any]:
    return {
        "id": str(element.get("id") or f"auto-{index}"),
        "type": str(element.get("type") or "action"),
        "text": str(element.get("text") or ""),
    }


def number_scenes(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Revision 0: number every scene heading 1, 2, 3..."""
    out: list[dict[str, Any]] = []
    number = 0
    for index, element in enumerate(elements):
        item = _clean(element, index)
        if item["type"] == "scene_heading":
            number += 1
            item["scene_number"] = str(number)
        item["changed"] = False
        out.append(item)
    return out


def _anchor(prev: list[dict[str, Any]], index: int, new_ids: set[str]) -> str | None:
    for j in range(index - 1, -1, -1):
        if prev[j]["id"] in new_ids:
            return prev[j]["id"]
    return None


def build_revision(
    prev: list[dict[str, Any]], new_elements: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Compare the working script with the previous revision.

    Existing scenes keep their numbers, inserted scenes get 24A-style labels, removed scenes
    become OMITTED placeholders, and every new, edited or restored line is marked changed.
    """
    prev = [dict(e) for e in prev]
    new = [_clean(e, i) for i, e in enumerate(new_elements)]
    prev_by_id = {e["id"]: e for e in prev}
    new_ids = {e["id"] for e in new}
    used = {e["scene_number"] for e in prev if e.get("scene_number")}

    omitted: list[tuple[str | None, dict[str, Any]]] = []
    deleted_anchors: set[str] = set()
    deleted_lines = 0
    owner_kept = True
    for index, element in enumerate(prev):
        if element["type"] == "scene_heading":
            owner_kept = element["id"] in new_ids
        if element["id"] in new_ids:
            continue
        anchor = _anchor(prev, index, new_ids)
        if element["type"] == "scene_heading":
            omitted.append(
                (
                    anchor,
                    {
                        "id": element["id"],
                        "type": "scene_heading",
                        "text": "OMITTED",
                        "scene_number": element.get("scene_number") or "",
                        "omitted": True,
                        "changed": not element.get("omitted", False),
                    },
                )
            )
        elif owner_kept and not element.get("omitted"):
            deleted_lines += 1
            if anchor:
                deleted_anchors.add(anchor)

    out: list[dict[str, Any]] = []
    last_label: str | None = None
    new_scenes = 0
    for anchor, placeholder in omitted:
        if anchor is None:
            out.append(placeholder)
            last_label = placeholder["scene_number"] or last_label

    blocks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for element in new:
        if element["type"] == "scene_heading" and current:
            blocks.append(current)
            current = []
        current.append(element)
    if current:
        blocks.append(current)

    for block in blocks:
        block_ids = {e["id"] for e in block}
        for element in block:
            item = dict(element)
            old = prev_by_id.get(element["id"])
            if element["type"] == "scene_heading":
                if old and old.get("scene_number"):
                    label = old["scene_number"]
                    changed = bool(old.get("omitted")) or old["text"] != element["text"] or old["type"] != element["type"]
                else:
                    label = next_scene_label(last_label, used)
                    used.add(label)
                    changed = True
                    new_scenes += 1
                item["scene_number"] = label
                last_label = label
            else:
                changed = old is None or old["type"] != element["type"] or old["text"] != element["text"]
            if element["id"] in deleted_anchors:
                changed = True
            item["changed"] = changed
            out.append(item)
        for anchor, placeholder in omitted:
            if anchor is not None and anchor in block_ids:
                out.append(placeholder)
                last_label = placeholder["scene_number"] or last_label

    stats = {
        "changed_lines": sum(1 for e in out if e.get("changed") and not e.get("omitted")),
        "new_scenes": new_scenes,
        "omitted_scenes": sum(1 for e in out if e.get("omitted") and e.get("changed")),
        "deleted_lines": deleted_lines,
    }
    return out, stats
