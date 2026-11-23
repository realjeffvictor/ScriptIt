import pytest

from app.services.ai_shots import AIShotError, parse_shots, scene_text


def test_parses_json_inside_code_fences_and_fixes_unknown_sizes():
    raw = '```json\n[{"shot_size": "close-up", "subject": "Maya", "purpose": "Show fear", "duration_seconds": 4},' \
          '{"shot_size": "Giant Shot", "subject": "Room", "duration_seconds": "x"}]\n```'
    shots = parse_shots(raw)
    assert shots[0]["shot_size"] == "Close-Up"
    assert shots[0]["duration_seconds"] == 4
    assert shots[1]["shot_size"] == "Medium Shot"
    assert shots[1]["duration_seconds"] == 5
    assert shots[0]["camera_angle"] == "Eye level"


def test_limits_to_eight_shots_and_skips_empty_items():
    raw = "[" + ",".join(['{"subject": "S%d"}' % i for i in range(12)] + ["{}", "5"]) + "]"
    assert len(parse_shots(raw)) == 8


def test_rejects_garbage():
    for raw in ("Sorry, I cannot do that", "[]", "{not json}", "[{}]"):
        with pytest.raises(AIShotError):
            parse_shots(raw)


def test_scene_text_formats_dialogue():
    text = scene_text([{"type": "character", "text": "Maya"}, {"type": "dialogue", "text": "Hello."}])
    assert text.splitlines()[0] == "MAYA"
    assert "Hello." in text.splitlines()[1]
