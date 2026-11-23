import io

import pytest

from app.services.package_pdf import storyboard_pdf, tables_pdf
from app.services.script_analysis import analyse_script, eighths_text, interior_exterior
from app.services.shooting_script import number_scenes


def el(kind, text):
    return {"id": f"{kind}-{text}", "type": kind, "text": text}


SCRIPT = number_scenes([
    el("scene_heading", "INT. HOUSE - DAY"),
    el("action", "Maya waits."),
    el("character", "MAYA"), el("dialogue", "You came."),
    el("character", "TUNDE (O.S.)"), el("dialogue", "I said I would."),
    el("scene_heading", "EXT. MARKET - NIGHT"),
    el("action", "Rain."),
    el("character", "MAYA"), el("dialogue", "Run."),
    el("scene_heading", "INT. HOUSE - NIGHT"),
    el("action", "Silence."),
])


def test_scene_cast_and_location_analysis():
    result = analyse_script(SCRIPT)
    assert [s["ref"] for s in result["scenes"]] == ["1", "2", "3"]
    assert [c["name"] for c in result["cast"]] == ["MAYA", "TUNDE"]
    maya = result["cast"][0]
    assert maya["scenes"] == ["1", "2"] and maya["lines"] == 2
    house = next(p for p in result["locations"] if p["location"] == "HOUSE")
    assert house["scenes"] == ["1", "3"] and house["day"] == 1 and house["night"] == 1
    assert result["scenes"][1]["ie"] == "EXT" and result["scenes"][1]["day_night"] == "Night"
    assert all(s["eighths"] >= 1 and s["page"] == 1 for s in result["scenes"])


def test_omitted_scenes_are_left_out():
    script = [dict(e) for e in SCRIPT]
    heading = next(e for e in script if e["type"] == "scene_heading" and e["scene_number"] == "2")
    heading["omitted"] = True
    heading["text"] = "OMITTED"
    assert [s["ref"] for s in analyse_script(script)["scenes"]] == ["1", "3"]


def test_eighths_and_heading_labels():
    assert eighths_text(1) == "1/8" and eighths_text(8) == "1" and eighths_text(11) == "1 3/8"
    assert interior_exterior("INT./EXT. CAR - DAY") == "INT/EXT"
    assert interior_exterior("INT. BAR/GRILL - DAY") == "INT"
    assert interior_exterior("EXT. STREET - NIGHT") == "EXT"


def test_tables_pdf_handles_accents_and_markup():
    pdf = tables_pdf(
        "T & Co <test>", "sub",
        [
            {"heading": "H", "headers": ["A", "B"], "rows": [["ẹ ọ ṣ", "x < y & z"]], "weights": [1, 2]},
            {"heading": "Empty", "headers": ["A"], "rows": [], "page_break_before": True},
        ],
    )
    assert pdf.startswith(b"%PDF")


def test_storyboard_pdf_with_and_without_image():
    pil_image = pytest.importorskip("PIL.Image")
    buffer = io.BytesIO()
    pil_image.new("RGB", (160, 90), "red").save(buffer, "PNG")
    frames = [
        {"scene_ref": "1", "status": "approved", "camera_framing": "Close-Up", "visual_description": "Maya", "image": buffer.getvalue()},
        {"scene_ref": "2", "status": "draft"},
    ]
    assert storyboard_pdf("T", "s", frames).startswith(b"%PDF")
