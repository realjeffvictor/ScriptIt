from app.services.planning import suggest_schedule, summarize_budget


def test_budget_totals_and_contingency():
    lines = [
        {"department": "Camera", "quantity": 2, "unit_cost_minor": 50_000, "status": "estimate", "scene_id": 1},
        {"department": "Cast", "quantity": 1, "unit_cost_minor": 100_000, "status": "confirmed", "shooting_day_id": 7},
    ]
    result = summarize_budget(lines, contingency_percent=10, shooting_days=2)
    assert result["subtotal_minor"] == 200_000
    assert result["contingency_minor"] == 20_000
    assert result["total_minor"] == 220_000
    assert result["by_department"] == {"Camera": 100_000, "Cast": 100_000}
    assert result["confirmed_minor"] == 100_000
    assert result["estimated_minor"] == 100_000
    assert result["per_scene"] == {1: 100_000}
    assert result["per_day"] == {7: 100_000}
    assert result["average_per_shooting_day_minor"] == 110_000


def test_schedule_groups_by_location_and_day_night():
    scenes = [
        {"id": 1, "scene_number": 1, "location": "Market", "day_night": "day", "pages": 2},
        {"id": 2, "scene_number": 2, "location": "Market", "day_night": "day", "pages": 2},
        {"id": 3, "scene_number": 3, "location": "Market", "day_night": "night", "pages": 1},
        {"id": 4, "scene_number": 4, "location": "Market", "day_night": "day", "pages": 2},
    ]
    days = suggest_schedule(scenes, max_pages_per_day=5)
    assert [d["scene_ids"] for d in days] == [[1, 2], [4], [3]]
    assert days[2]["day_night"] == "night"
