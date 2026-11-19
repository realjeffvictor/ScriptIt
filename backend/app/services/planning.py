"""Pure helpers for budget totals and schedule suggestions (no database, no AI)."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable


def line_total_minor(quantity: float, unit_cost_minor: int) -> int:
    """Line total in minor units (kobo, cents, pence)."""
    return int(round(float(quantity) * int(unit_cost_minor)))


def summarize_budget(
    lines: Iterable[dict[str, Any]],
    contingency_percent: float = 10.0,
    shooting_days: int = 0,
) -> dict[str, Any]:
    by_department: dict[str, int] = defaultdict(int)
    per_scene: dict[int, int] = defaultdict(int)
    per_day: dict[int, int] = defaultdict(int)
    confirmed = 0
    estimated = 0
    subtotal = 0

    for line in lines:
        total = line_total_minor(line.get("quantity", 1), line.get("unit_cost_minor", 0))
        subtotal += total
        by_department[line.get("department") or "Unassigned"] += total
        if line.get("status") in ("quoted", "confirmed"):
            confirmed += total
        else:
            estimated += total
        if line.get("scene_id") is not None:
            per_scene[line["scene_id"]] += total
        if line.get("shooting_day_id") is not None:
            per_day[line["shooting_day_id"]] += total

    contingency = int(round(subtotal * max(float(contingency_percent), 0.0) / 100.0))
    total_with_contingency = subtotal + contingency
    return {
        "subtotal_minor": subtotal,
        "contingency_minor": contingency,
        "total_minor": total_with_contingency,
        "confirmed_minor": confirmed,   # quotes and confirmed costs
        "estimated_minor": estimated,   # still estimates
        "by_department": dict(by_department),
        "per_scene": dict(per_scene),
        "per_day": dict(per_day),
        "average_per_shooting_day_minor": (
            total_with_contingency // shooting_days if shooting_days > 0 else None
        ),
    }


def suggest_schedule(scenes: list[dict[str, Any]], max_pages_per_day: float = 5.0) -> list[dict[str, Any]]:
    """Group scenes by location and day/night, then fill days up to max_pages_per_day.

    Each scene dict needs: id, scene_number, location, day_night, pages.
    This is a starting suggestion only; the team can rearrange everything.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    order: list[tuple[str, str]] = []
    for scene in sorted(scenes, key=lambda s: s["scene_number"]):
        key = ((scene.get("location") or "Unknown").strip().upper(), scene.get("day_night") or "day")
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(scene)

    days: list[dict[str, Any]] = []
    for key in order:
        current: dict[str, Any] | None = None
        for scene in groups[key]:
            pages = float(scene.get("pages") or 1.0)
            if current is None or current["pages"] + pages > max_pages_per_day:
                current = {
                    "day_number": len(days) + 1,
                    "location": key[0],
                    "day_night": key[1],
                    "scene_ids": [],
                    "pages": 0.0,
                }
                days.append(current)
            current["scene_ids"].append(scene["id"])
            current["pages"] = round(current["pages"] + pages, 2)
    return days
