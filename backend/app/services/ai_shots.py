"""AI-written shot suggestions for one scene, using the project's existing AI settings."""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from fastapi import HTTPException

from app.ai.provider import create_chat_request, response_text

SHOT_SIZES = [
    "Extreme Wide Shot", "Wide Shot", "Medium Wide Shot", "Medium Shot", "Medium Close-Up",
    "Close-Up", "Extreme Close-Up", "Over-the-Shoulder", "Point-of-View", "Two-Shot",
    "Establishing Shot", "Insert Shot",
]
MAX_SCENE_CHARS = 7000
MAX_SHOTS = 8
NOTE = "AI suggestion from the scene text. The director decides."


class AIShotError(Exception):
    pass


def scene_text(elements: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for element in elements:
        kind = element.get("type")
        text = str(element.get("text") or "").strip()
        if not text:
            continue
        if kind == "character":
            lines.append(text.upper())
        elif kind in ("dialogue", "parenthetical"):
            lines.append("    " + text)
        else:
            lines.append(text)
    return "\n".join(lines)[:MAX_SCENE_CHARS]


def _match_size(value: str) -> str:
    wanted = value.strip().lower()
    for size in SHOT_SIZES:
        if size.lower() == wanted:
            return size
    return "Medium Shot"


def _clean_item(item: Any) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None

    def text(key: str, limit: int) -> str:
        return str(item.get(key) or "").strip()[:limit]

    try:
        duration = max(0, min(120, int(item.get("duration_seconds"))))
    except (TypeError, ValueError):
        duration = 5
    cleaned = {
        "shot_size": _match_size(text("shot_size", 40)),
        "camera_angle": text("camera_angle", 60) or "Eye level",
        "camera_movement": text("camera_movement", 60) or "Static",
        "subject": text("subject", 200),
        "action": text("action", 3000),
        "composition": text("composition", 3000),
        "lens": text("lens", 60),
        "lighting": text("lighting", 2000),
        "duration_seconds": duration,
        "audio": text("audio", 2000),
        "purpose": text("purpose", 2000),
        "notes": NOTE,
    }
    return cleaned if (cleaned["subject"] or cleaned["action"] or cleaned["purpose"]) else None


def parse_shots(raw: str) -> list[dict[str, Any]]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip(), flags=re.I)
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start == -1 or end <= start:
        raise AIShotError("The AI did not return a shot list. Please try again.")
    try:
        items = json.loads(cleaned[start:end + 1])
    except ValueError as error:
        raise AIShotError("The AI returned a shot list that could not be read. Please try again.") from error
    if not isinstance(items, list):
        raise AIShotError("The AI did not return a shot list. Please try again.")
    shots = [shot for shot in (_clean_item(item) for item in items[:MAX_SHOTS]) if shot]
    if not shots:
        raise AIShotError("The AI returned no usable shots. Please try again.")
    return shots


def _extract_text(data: dict[str, Any]) -> str:
    try:
        text = response_text(data)
        if text:
            return text
    except Exception:  # fall back to the common response layouts below
        pass
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        return str(((choices[0] or {}).get("message") or {}).get("content") or "")
    content = data.get("content")
    if isinstance(content, list):
        return "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return ""


def suggest_shots_with_ai(
    project: dict[str, str],
    heading: str,
    body: list[dict[str, Any]],
    previous_heading: str,
    next_heading: str,
) -> list[dict[str, Any]]:
    context = "\n".join(
        f"{label}: {value}"
        for label, value in (
            ("Title", project.get("title")),
            ("Genre", project.get("genre")),
            ("Setting", project.get("setting")),
            ("Period", project.get("period")),
            ("Logline", project.get("logline")),
        )
        if value
    )
    system = (
        "You are a film shot-list assistant working for the director. You propose shots only for the one scene "
        "you are given. You reply with a JSON array and nothing else."
    )
    user = (
        f"{context}\n\n"
        f"Previous scene heading: {previous_heading or 'none'}\n"
        f"Next scene heading: {next_heading or 'none'}\n\n"
        f"SCENE HEADING: {heading}\n"
        f"SCENE TEXT:\n{scene_text(body) or '(no action or dialogue yet)'}\n\n"
        f"Propose 3 to {MAX_SHOTS} shots that cover this scene. Choose each shot for a dramatic reason tied to what "
        "happens in the scene text, not to fill space.\n"
        "Rules:\n"
        "- Use only the characters, props and events in the scene text. Do not invent new ones.\n"
        "- Match lighting to the time of day in the heading, and respect the setting and period.\n"
        f"- shot_size must be exactly one of: {', '.join(SHOT_SIZES)}.\n"
        "- duration_seconds is a realistic estimate in whole seconds.\n"
        "- purpose is one short sentence saying what the shot does for the story.\n"
        'Each array item has these string keys: "shot_size", "camera_angle", "camera_movement", "subject", '
        '"action", "composition", "lens", "lighting", "audio", "purpose", and a number key "duration_seconds".\n'
        "Reply with the JSON array only."
    )
    request = create_chat_request(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        stream=False,
        temperature=0.4,
    )
    try:
        with urlopen(request, timeout=120) as response:  # noqa: S310 (URL comes from provider settings)
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise AIShotError(f"The AI service returned an error ({error.code}). Check AI_API_KEY and AI_MODEL.") from error
    except (URLError, TimeoutError, OSError) as error:
        raise AIShotError("Could not reach the AI service. Check your connection and try again.") from error
    except ValueError as error:
        raise AIShotError("The AI service sent an unreadable response.") from error
    try:
        text = _extract_text(data)
    except HTTPException as error:
        raise AIShotError(str(error.detail)) from error
    return parse_shots(text)
