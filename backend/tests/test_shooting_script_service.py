from datetime import datetime

from app.services.script_pdf import CAPACITY, layout, render_pdf
from app.services.shooting_script import build_revision, number_scenes, revision_color


def el(id, type, text):
    return {"id": id, "type": type, "text": text}


BASE = [
    el("h1", "scene_heading", "INT. HOUSE - DAY"),
    el("a1", "action", "Maya waits."),
    el("h2", "scene_heading", "EXT. STREET - NIGHT"),
    el("a2", "action", "Rain falls."),
    el("h3", "scene_heading", "INT. SHOP - DAY"),
    el("a3", "action", "A bell rings."),
]


def headings(elements):
    return [e for e in elements if e["type"] == "scene_heading"]


def test_lock_numbers_scenes_in_order():
    locked = number_scenes(BASE)
    assert [e["scene_number"] for e in headings(locked)] == ["1", "2", "3"]
    assert not any(e["changed"] for e in locked)


def test_inserted_scene_gets_letter_label():
    locked = number_scenes(BASE)
    new = BASE[:2] + [el("hx", "scene_heading", "INT. YARD - DAY"), el("ax", "action", "Birds sing.")] + BASE[2:]
    out, stats = build_revision(locked, new)
    assert [e["scene_number"] for e in headings(out)] == ["1", "1A", "2", "3"]
    assert stats["new_scenes"] == 1
    assert stats["changed_lines"] == 2


def test_second_insert_uses_next_letter_and_old_scenes_stay_unchanged():
    locked = number_scenes(BASE)
    new1 = BASE[:2] + [el("hx", "scene_heading", "INT. YARD - DAY"), el("ax", "action", "Birds.")] + BASE[2:]
    rev1, _ = build_revision(locked, new1)
    new2 = BASE[:2] + [
        el("hx", "scene_heading", "INT. YARD - DAY"),
        el("ax", "action", "Birds."),
        el("hy", "scene_heading", "INT. GARAGE - DAY"),
        el("ay", "action", "Tools."),
    ] + BASE[2:]
    rev2, stats = build_revision(rev1, new2)
    assert [e["scene_number"] for e in headings(rev2)] == ["1", "1A", "1B", "2", "3"]
    assert [e["id"] for e in rev2 if e["changed"]] == ["hy", "ay"]
    assert stats["new_scenes"] == 1


def test_removed_scene_becomes_omitted_and_keeps_its_number():
    locked = number_scenes(BASE)
    new = [BASE[0], BASE[1], BASE[4], BASE[5]]
    out, stats = build_revision(locked, new)
    assert [e["scene_number"] for e in headings(out)] == ["1", "2", "3"]
    assert [e["text"] for e in headings(out)] == ["INT. HOUSE - DAY", "OMITTED", "INT. SHOP - DAY"]
    assert headings(out)[1]["omitted"] is True
    assert stats["omitted_scenes"] == 1
    assert stats["deleted_lines"] == 0
    again, stats2 = build_revision(out, new)
    assert [e["scene_number"] for e in headings(again)] == ["1", "2", "3"]
    assert not any(stats2.values())


def test_restored_scene_keeps_old_number_and_is_marked_changed():
    locked = number_scenes(BASE)
    omitted, _ = build_revision(locked, [BASE[0], BASE[1], BASE[4], BASE[5]])
    restored, stats = build_revision(omitted, BASE)
    assert [e["scene_number"] for e in headings(restored)] == ["1", "2", "3"]
    assert not any(e.get("omitted") for e in restored)
    assert headings(restored)[1]["changed"] is True
    assert stats["changed_lines"] >= 2


def test_edited_line_is_the_only_one_marked():
    locked = number_scenes(BASE)
    new = [dict(e) for e in BASE]
    new[3]["text"] = "Heavy rain falls."
    out, stats = build_revision(locked, new)
    assert [e["id"] for e in out if e["changed"]] == ["a2"]
    assert stats["changed_lines"] == 1


def test_deleted_line_marks_the_line_before_it():
    locked = number_scenes(BASE)
    new = [e for e in BASE if e["id"] != "a2"]
    out, stats = build_revision(locked, new)
    assert stats["deleted_lines"] == 1
    assert next(e for e in out if e["id"] == "h2")["changed"] is True


def test_revision_colours_follow_the_standard_order_then_repeat():
    assert revision_color(0) == "White"
    assert revision_color(1) == "Blue"
    assert revision_color(8) == "Cherry"
    assert revision_color(9) == "Second White"
    assert revision_color(10) == "Second Blue"


def _long_script():
    elements = []
    for k in range(60):
        elements.append(el(f"h{k}", "scene_heading", f"INT. PLACE {k} - DAY"))
        for j in range(3):
            elements.append(el(f"a{k}-{j}", "action", f"Something happens in scene {k}, beat {j}."))
        elements.append(el(f"c{k}", "character", "MAYA"))
        elements.append(el(f"d{k}", "dialogue", "I am not going anywhere until somebody tells me the truth."))
    return number_scenes(elements)


def test_pagination_respects_page_capacity_and_never_strands_a_heading():
    pages = layout(_long_script())
    assert len(pages) > 1
    for page in pages:
        assert max(item["line"] for item in page) < CAPACITY
        assert page[-1]["num"] is None


def test_pdf_is_generated_for_full_and_revised_only():
    script = _long_script()
    full = render_pdf(script, {"title": "Test"}, "Test", 0, "White", datetime(2026, 11, 19))
    assert full.startswith(b"%PDF") and len(full) > 1000
    revised = render_pdf(script, {}, "Test", 1, "Blue", datetime(2026, 11, 19), revised_only=True)
    assert revised.startswith(b"%PDF")
