"""Rule-based starter shots for one scene. These are proposals only; the director decides."""
from __future__ import annotations

import re
from typing import Any

PREFIX = re.compile(r"^(INT\.?\s*/\s*EXT\.?|EXT\.?\s*/\s*INT\.?|I\s*/\s*E\.?|INT\.?|EXT\.?)\s*", re.I)
INSERT_RE = re.compile(
    r"\b(letter|phone|message|photo|photograph|screen|map|document|newspaper|email|envelope|receipt|ticket)s?\b",
    re.I,
)
LENS = {
    "Establishing Shot": "24mm",
    "Wide Shot": "24mm",
    "Medium Wide Shot": "28-35mm",
    "Two-Shot": "35mm",
    "Medium Shot": "35-50mm",
    "Over-the-Shoulder": "50mm",
    "Medium Close-Up": "50-85mm",
    "Close-Up": "85mm",
    "Insert Shot": "50mm or macro",
}
NOTE = "Starter suggestion from the script text. The director decides."


def parse_heading(heading: str) -> tuple[bool, str, str]:
    """Returns (is_exterior, location, time_of_day)."""
    text = heading.strip()
    parts = text.split(" - ")
    head = " - ".join(parts[:-1]) if len(parts) > 1 else text
    time = parts[-1].strip().upper() if len(parts) > 1 else ""
    upper = head.upper()
    is_ext = upper.startswith("EXT") and "/" not in upper
    location = PREFIX.sub("", head).strip().upper()
    return is_ext, location, time


def lighting_for(time: str, is_ext: bool) -> str:
    if any(word in time for word in ("NIGHT", "EVENING")):
        return "Night: practical lights and controlled contrast"
    if any(word in time for word in ("DAWN", "DUSK", "SUNSET", "SUNRISE")):
        return "Low natural light; check the timing window"
    return "Natural daylight, add fill as needed" if is_ext else "Window light with fill; balance practical lights"


def clean_name(text: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", text).strip().upper()


def analyse_scene(body: list[dict[str, Any]]) -> tuple[list[str], int, int, str | None, str]:
    speakers: list[str] = []
    dialogue_lines = 0
    words = 0
    insert_hint: str | None = None
    first_action = ""
    for element in body:
        kind = element.get("type")
        text = str(element.get("text") or "")
        words += len(text.split())
        if kind == "character":
            name = clean_name(text)
            if name and name not in speakers:
                speakers.append(name)
        elif kind == "dialogue":
            dialogue_lines += 1
        elif kind == "action":
            if not first_action:
                first_action = text.strip()[:240]
            if insert_hint is None:
                match = INSERT_RE.search(text)
                if match:
                    insert_hint = match.group(1).lower()
    return speakers, dialogue_lines, words, insert_hint, first_action


def suggest_shots(heading: str, body: list[dict[str, Any]]) -> list[dict[str, Any]]:
    is_ext, location, time = parse_heading(heading)
    speakers, dialogue_lines, words, insert_hint, first_action = analyse_scene(body)
    place = location.title() or "the location"
    lighting = lighting_for(time, is_ext)
    audio_main = "Dialogue" if speakers else "Ambient sound"
    plans: list[dict[str, Any]] = []

    def add(size: str, subject: str, purpose: str, composition: str, action: str = "", audio: str | None = None) -> None:
        plans.append(
            {
                "shot_size": size,
                "camera_angle": "Eye level",
                "camera_movement": "Static",
                "subject": subject[:200],
                "action": action,
                "composition": composition,
                "lens": LENS.get(size, ""),
                "lighting": lighting,
                "audio": audio or audio_main,
                "purpose": purpose,
                "notes": NOTE,
            }
        )

    if is_ext:
        add("Establishing Shot", place, "Orient the audience in the location and time of day.",
            "Show the whole space with room for the action.", first_action, "Ambient sound")
    else:
        add("Wide Shot", place, "Show the space and where everyone is, so later shots cut together cleanly.",
            "Master shot covering the whole scene.", first_action)

    if len(speakers) >= 3:
        add("Medium Wide Shot", "Group: " + ", ".join(speakers[:4]),
            "Keep the whole group in one frame while they interact.", "Group framing, everyone readable.")
    elif len(speakers) == 2:
        a, b = speakers
        add("Two-Shot", f"{a} and {b}", f"Show the relationship between {a} and {b}.",
            "Both characters in frame, space between them tells the story.")
        add("Over-the-Shoulder", f"{a} (over {b}'s shoulder)", f"Give weight to {a}'s lines and the reaction on their face.",
            f"Favour {a}, {b}'s shoulder in the foreground.")
        add("Over-the-Shoulder", f"{b} (over {a}'s shoulder)", f"Reverse angle on {b}.",
            f"Favour {b}, {a}'s shoulder in the foreground.")
    elif len(speakers) == 1:
        who = speakers[0]
        add("Medium Shot", who, f"Stay with {who} while they speak.", f"{who} centred or off-centre, room to breathe.")
        if dialogue_lines >= 3:
            add("Close-Up", who, f"Emphasise the emotion of {who}'s key lines.", "Face fills the frame.")
    else:
        add("Medium Shot", "Main action", "Follow the main action of the scene.", "Frame the action clearly.", first_action)

    if insert_hint:
        add("Insert Shot", f"Detail: {insert_hint}", "Show the detail the audience needs to read or recognise.",
            "Tight on the object, readable at a glance.")

    total_seconds = max(10, round(words / 2.5))
    each = max(3, total_seconds // len(plans))
    for plan in plans:
        plan["duration_seconds"] = each
    return plans
