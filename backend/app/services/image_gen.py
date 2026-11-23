"""Storyboard image storage and optional AI image generation (OpenAI-compatible images API)."""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
# Image settings live in their own file so they never clash with the main settings class.
load_dotenv(BACKEND_DIR / ".env.images", override=False)

UPLOAD_ROOT = BACKEND_DIR / "uploads" / "storyboards"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp)$")
MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


class ImageGenerationError(Exception):
    pass


def _setting(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def daily_limit() -> int:
    try:
        return max(0, int(_setting("IMAGE_DAILY_LIMIT", "40")))
    except ValueError:
        return 40


def image_status() -> dict[str, Any]:
    key = _setting("IMAGE_API_KEY")
    return {
        "configured": bool(key),
        "missing_variable": None if key else "IMAGE_API_KEY",
        "model": _setting("IMAGE_MODEL", "gpt-image-1-mini"),
        "daily_limit": daily_limit(),
    }


def detect_image_type(data: bytes) -> str | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(project_id: int, data: bytes) -> str:
    extension = detect_image_type(data)
    if extension is None:
        raise ValueError("Only PNG, JPEG or WEBP images are accepted.")
    folder = UPLOAD_ROOT / str(int(project_id))
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    (folder / filename).write_bytes(data)
    return filename


def image_path(project_id: int, filename: str) -> Path | None:
    if not FILENAME_RE.match(filename or ""):
        return None
    path = UPLOAD_ROOT / str(int(project_id)) / filename
    return path if path.is_file() else None


def delete_image_file(project_id: int, filename: str) -> None:
    path = image_path(project_id, filename)
    if path is not None:
        path.unlink(missing_ok=True)


def build_prompt(frame: dict[str, Any], project: dict[str, Any], look: str, style_notes: str) -> str:
    if look == "color":
        style = "Cinematic colour concept frame for a film storyboard, natural lighting, realistic proportions."
    else:
        style = "Black and white pencil storyboard frame for a film, loose clean linework with simple tonal shading, no colour."
    parts = [style, "One single shot, widescreen composition."]
    labelled = [
        ("Shot and framing", frame.get("camera_framing")),
        ("What we see", frame.get("visual_description")),
        ("Characters and positions", frame.get("character_positioning")),
        ("Setting", frame.get("environment")),
        ("Lighting", frame.get("lighting")),
        ("Action in the frame", frame.get("action")),
    ]
    for label, value in labelled:
        text = str(value or "").strip()
        if text:
            parts.append(f"{label}: {text}")
    world = ", ".join(str(x) for x in (project.get("setting"), project.get("period"), project.get("country")) if x)
    if world:
        parts.append(f"Story world: {world}.")
    if (style_notes or "").strip():
        parts.append(f"Keep the look consistent with these notes: {style_notes.strip()}")
    parts.append("Fictional characters only. No text, captions, speech bubbles, logos, brand names or watermarks.")
    return "\n".join(parts)[:3800]


def _provider_error(error: urllib.error.HTTPError) -> str:
    message = ""
    try:
        body = json.loads(error.read().decode("utf-8", errors="replace"))
        detail = body.get("error")
        message = str(detail.get("message") if isinstance(detail, dict) else detail or "")
    except Exception:
        pass
    if error.code == 401:
        return "The image service rejected the API key. Check IMAGE_API_KEY."
    if error.code == 429:
        return "The image service says you have hit a rate or spending limit. " + message[:200]
    return (message or f"The image service returned an error ({error.code}).")[:300]


def _download(url: str) -> bytes:
    if not url.lower().startswith("https://"):
        raise ImageGenerationError("The image service returned an unsupported link.")
    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (https only, checked above)
            data = response.read(MAX_DOWNLOAD_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise ImageGenerationError("Could not download the generated image.") from error
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise ImageGenerationError("The generated image is too large.")
    return data


def generate_image(prompt: str) -> bytes:
    key = _setting("IMAGE_API_KEY")
    if not key:
        raise ImageGenerationError("AI image generation is not set up. Add IMAGE_API_KEY to backend/.env.images and restart the API.")
    base = _setting("IMAGE_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    payload: dict[str, Any] = {
        "model": _setting("IMAGE_MODEL", "gpt-image-1-mini"),
        "prompt": prompt,
        "size": _setting("IMAGE_SIZE", "1536x1024"),
        "n": 1,
    }
    quality = _setting("IMAGE_QUALITY", "low")
    if quality:
        payload["quality"] = quality
    request = urllib.request.Request(
        f"{base}/images/generations",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ImageGenerationError(_provider_error(error)) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise ImageGenerationError("Could not reach the image service. Check your connection and IMAGE_API_BASE_URL.") from error
    except ValueError as error:
        raise ImageGenerationError("The image service sent an unreadable response.") from error

    items = body.get("data") or []
    first = items[0] if items and isinstance(items[0], dict) else {}
    if first.get("b64_json"):
        try:
            return base64.b64decode(first["b64_json"])
        except ValueError as error:
            raise ImageGenerationError("The image service sent damaged image data.") from error
    if first.get("url"):
        return _download(str(first["url"]))
    raise ImageGenerationError("The image service returned no image.")
