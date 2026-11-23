from app.services.image_gen import FILENAME_RE, build_prompt, detect_image_type
from app.services.shot_suggestions import parse_heading, suggest_shots


def el(kind, text):
    return {"type": kind, "text": text}


def test_two_speaker_scene_gets_master_and_reverse_pair():
    body = [
        el("action", "Maya waits by the window."),
        el("character", "MAYA"), el("dialogue", "You came."),
        el("character", "TUNDE (O.S.)"), el("dialogue", "I said I would."),
        el("character", "MAYA (CONT'D)"), el("dialogue", "Sit down."),
    ]
    sizes = [s["shot_size"] for s in suggest_shots("INT. HOUSE - DAY", body)]
    assert sizes == ["Wide Shot", "Two-Shot", "Over-the-Shoulder", "Over-the-Shoulder"]


def test_exterior_scene_starts_with_establishing_shot_and_night_lighting():
    shots = suggest_shots("EXT. MARKET - NIGHT", [el("action", "Rain falls on the stalls.")])
    assert shots[0]["shot_size"] == "Establishing Shot"
    assert "Night" in shots[0]["lighting"]


def test_insert_shot_for_readable_detail():
    body = [el("action", "She unfolds the letter and reads."), el("character", "AMA"), el("dialogue", "No.")]
    assert "Insert Shot" in [s["shot_size"] for s in suggest_shots("INT. ROOM - DAY", body)]


def test_durations_have_a_minimum():
    assert all(s["duration_seconds"] >= 3 for s in suggest_shots("INT. ROOM - DAY", [el("action", "Silence.")]))


def test_parse_heading():
    assert parse_heading("EXT. MARKET - NIGHT") == (True, "MARKET", "NIGHT")
    assert parse_heading("INT./EXT. CAR - DAY")[0] is False


def test_detect_image_type():
    assert detect_image_type(b"\x89PNG\r\n\x1a\n" + b"0" * 20) == "png"
    assert detect_image_type(b"\xff\xd8\xff\xe0" + b"0" * 20) == "jpg"
    assert detect_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "webp"
    assert detect_image_type(b"<html>") is None
    assert detect_image_type(b"") is None


def test_filename_guard_blocks_path_tricks():
    assert FILENAME_RE.match("a" * 32 + ".png")
    assert not FILENAME_RE.match("../../etc/passwd")
    assert not FILENAME_RE.match("a" * 32 + ".svg")


def test_prompt_keeps_story_details_and_forbids_text():
    prompt = build_prompt(
        {"camera_framing": "Close-Up", "visual_description": "Maya reads a letter"},
        {"setting": "Lagos", "period": "1975"},
        "sketch",
        "Maya: short natural hair",
    )
    for expected in ("Maya reads a letter", "Lagos", "short natural hair", "No text"):
        assert expected in prompt
