import json
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.core.auth import CurrentUserDep, DbDep
from app.models.preproduction import ProductionBreakdownScene
from app.models.production_planning import (
    BudgetLine,
    CallSheet,
    DayReport,
    ProductionBudget,
    ShootingDay,
    ShootingDayScene,
)
from app.models.project import Project
from app.services.planning import line_total_minor, suggest_schedule, summarize_budget

router = APIRouter(tags=["planning"])
BASE = "/api/v1/projects/{project_id}/production"
MAX_JSON_CHARS = 50_000

# (department, description, unit, scales_with_shooting_days)
STARTER_LINES = [
    ("Cast", "Cast fees", "item", False),
    ("Crew", "Crew fees", "day", True),
    ("Camera", "Camera and lenses hire", "day", True),
    ("Lighting and grip", "Lighting and grip hire", "day", True),
    ("Sound", "Sound equipment and recordist", "day", True),
    ("Art department", "Props, set dressing and costumes", "item", False),
    ("Transport", "Transport", "day", True),
    ("Catering", "Catering", "day", True),
    ("Accommodation", "Accommodation", "item", False),
    ("Post-production", "Editing, colour and sound mix", "item", False),
    ("Insurance and legal", "Insurance, permits and legal", "item", False),
]

CALL_SHEET_DEFAULTS: dict[str, Any] = {
    "crew_call": "",
    "weather": "",
    "nearest_hospital": "",
    "parking": "",
    "emergency_contact": "",
    "department_notes": "",
    "cast_calls": [],
}
DAY_REPORT_DEFAULTS: dict[str, Any] = {
    "scenes_completed": [],
    "scenes_partial": [],
    "pages_shot": "",
    "setups": "",
    "overtime_minutes": 0,
    "incidents": "",
    "notes": "",
}


# ---------- input models ----------
class BudgetUpdate(BaseModel):
    currency: Literal["NGN", "USD", "GBP"] | None = None
    contingency_percent: float | None = Field(default=None, ge=0, le=100)
    notes: str | None = Field(default=None, max_length=4000)


class LineInput(BaseModel):
    department: str = Field(default="Unassigned", min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    quantity: float = Field(default=1.0, ge=0, le=1_000_000)
    unit: str = Field(default="item", max_length=40)
    unit_cost_minor: int = Field(default=0, ge=0, le=10**12)
    status: Literal["estimate", "quoted", "confirmed"] = "estimate"
    scene_id: int | None = None
    shooting_day_id: int | None = None
    notes: str = Field(default="", max_length=2000)


class LineUpdate(BaseModel):
    department: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    quantity: float | None = Field(default=None, ge=0, le=1_000_000)
    unit: str | None = Field(default=None, max_length=40)
    unit_cost_minor: int | None = Field(default=None, ge=0, le=10**12)
    status: Literal["estimate", "quoted", "confirmed"] | None = None
    scene_id: int | None = None
    shooting_day_id: int | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SuggestInput(BaseModel):
    max_pages_per_day: float = Field(default=5.0, gt=0, le=20)
    replace: bool = False


class DayInput(BaseModel):
    shoot_date: date | None = None
    location: str = Field(default="", max_length=200)
    call_time: str = Field(default="", max_length=10)
    wrap_time: str = Field(default="", max_length=10)
    status: Literal["planned", "shot", "cancelled"] = "planned"
    notes: str = Field(default="", max_length=4000)


class DayUpdate(BaseModel):
    shoot_date: date | None = None
    location: str | None = Field(default=None, max_length=200)
    call_time: str | None = Field(default=None, max_length=10)
    wrap_time: str | None = Field(default=None, max_length=10)
    status: Literal["planned", "shot", "cancelled"] | None = None
    notes: str | None = Field(default=None, max_length=4000)


class DayScenesInput(BaseModel):
    scene_ids: list[int] = Field(default_factory=list)


class JsonDataInput(BaseModel):
    data: dict[str, Any]


# ---------- helpers ----------
def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _latest_scenes(db: DbDep, project_id: int) -> list[ProductionBreakdownScene]:
    latest = (
        db.query(func.max(ProductionBreakdownScene.version_id))
        .filter(ProductionBreakdownScene.project_id == project_id)
        .scalar()
    )
    if latest is None:
        return []
    return (
        db.query(ProductionBreakdownScene)
        .filter(
            ProductionBreakdownScene.project_id == project_id,
            ProductionBreakdownScene.version_id == latest,
        )
        .order_by(ProductionBreakdownScene.scene_number.asc(), ProductionBreakdownScene.id.asc())
        .all()
    )


def _scene_pages(scene: ProductionBreakdownScene) -> float:
    # Whole-page estimate from the breakdown's page range. Refine by hand if needed.
    if scene.page_start and scene.page_end and scene.page_end >= scene.page_start:
        return float(scene.page_end - scene.page_start + 1)
    return 1.0


def _scene_dict(scene: ProductionBreakdownScene) -> dict[str, Any]:
    return {
        "id": scene.id,
        "scene_number": scene.scene_number,
        "heading": scene.heading,
        "location": scene.location,
        "day_night": scene.day_night,
        "pages": _scene_pages(scene),
    }


def _check_links(db: DbDep, project_id: int, scene_id: int | None, day_id: int | None) -> None:
    if scene_id is not None:
        found = (
            db.query(ProductionBreakdownScene.id)
            .filter(ProductionBreakdownScene.id == scene_id, ProductionBreakdownScene.project_id == project_id)
            .first()
        )
        if not found:
            raise HTTPException(status_code=422, detail="Scene does not belong to this project.")
    if day_id is not None:
        found = (
            db.query(ShootingDay.id)
            .filter(ShootingDay.id == day_id, ShootingDay.project_id == project_id)
            .first()
        )
        if not found:
            raise HTTPException(status_code=422, detail="Shooting day does not belong to this project.")


def _get_budget(db: DbDep, project_id: int) -> ProductionBudget:
    budget = db.query(ProductionBudget).filter(ProductionBudget.project_id == project_id).first()
    if budget is None:
        budget = ProductionBudget(project_id=project_id)
        db.add(budget)
        db.commit()
        db.refresh(budget)
    return budget


def _line_dict(line: BudgetLine) -> dict[str, Any]:
    return {
        "id": line.id,
        "department": line.department,
        "description": line.description,
        "quantity": line.quantity,
        "unit": line.unit,
        "unit_cost_minor": line.unit_cost_minor,
        "total_minor": line_total_minor(line.quantity, line.unit_cost_minor),
        "status": line.status,
        "source": line.source,
        "scene_id": line.scene_id,
        "shooting_day_id": line.shooting_day_id,
        "notes": line.notes,
    }


def _budget_payload(db: DbDep, project_id: int) -> dict[str, Any]:
    budget = _get_budget(db, project_id)
    lines = db.query(BudgetLine).filter(BudgetLine.project_id == project_id).order_by(BudgetLine.id.asc()).all()
    day_count = db.query(ShootingDay).filter(ShootingDay.project_id == project_id).count()
    line_dicts = [_line_dict(line) for line in lines]
    summary = summarize_budget(line_dicts, budget.contingency_percent, day_count)
    return {
        "budget": {
            "currency": budget.currency,
            "contingency_percent": budget.contingency_percent,
            "notes": budget.notes,
        },
        "lines": line_dicts,
        "summary": summary,
        "note": "Figures marked 'estimate' are your own estimates, not confirmed quotations.",
    }


def _day_core(day: ShootingDay) -> dict[str, Any]:
    return {
        "id": day.id,
        "day_number": day.day_number,
        "shoot_date": day.shoot_date.isoformat() if day.shoot_date else None,
        "location": day.location,
        "call_time": day.call_time,
        "wrap_time": day.wrap_time,
        "status": day.status,
        "notes": day.notes,
    }


def _schedule_payload(db: DbDep, project_id: int) -> dict[str, Any]:
    days = (
        db.query(ShootingDay)
        .filter(ShootingDay.project_id == project_id)
        .order_by(ShootingDay.day_number.asc())
        .all()
    )
    all_scenes = db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.project_id == project_id).all()
    scene_by_id = {scene.id: scene for scene in all_scenes}
    links = (
        db.query(ShootingDayScene)
        .filter(ShootingDayScene.shooting_day_id.in_([d.id for d in days]))
        .order_by(ShootingDayScene.position.asc(), ShootingDayScene.id.asc())
        .all()
        if days
        else []
    )
    per_day: dict[int, list[dict[str, Any]]] = {d.id: [] for d in days}
    assigned: set[int] = set()
    for link in links:
        scene = scene_by_id.get(link.scene_id)
        if scene is not None:
            per_day[link.shooting_day_id].append(_scene_dict(scene))
            assigned.add(scene.id)
    out_days = []
    for day in days:
        item = _day_core(day)
        item["scenes"] = per_day[day.id]
        item["pages"] = round(sum(s["pages"] for s in per_day[day.id]), 2)
        out_days.append(item)
    unscheduled = [_scene_dict(s) for s in _latest_scenes(db, project_id) if s.id not in assigned]
    return {"days": out_days, "unscheduled": unscheduled}


def _day_or_404(db: DbDep, project_id: int, day_id: int) -> ShootingDay:
    day = db.query(ShootingDay).filter(ShootingDay.id == day_id, ShootingDay.project_id == project_id).first()
    if day is None:
        raise HTTPException(status_code=404, detail="Shooting day not found.")
    return day


def _delete_day(db: DbDep, day: ShootingDay) -> None:
    # Explicit deletes, so nothing depends on SQLite foreign-key cascade settings.
    db.query(ShootingDayScene).filter(ShootingDayScene.shooting_day_id == day.id).delete(synchronize_session=False)
    db.query(CallSheet).filter(CallSheet.shooting_day_id == day.id).delete(synchronize_session=False)
    db.query(DayReport).filter(DayReport.shooting_day_id == day.id).delete(synchronize_session=False)
    db.query(BudgetLine).filter(BudgetLine.shooting_day_id == day.id).update(
        {BudgetLine.shooting_day_id: None}, synchronize_session=False
    )
    db.delete(day)


def _json_size_ok(data: dict[str, Any]) -> None:
    if len(json.dumps(data, default=str)) > MAX_JSON_CHARS:
        raise HTTPException(status_code=422, detail="Data is too large.")


# ---------- budget ----------
@router.get(BASE + "/budget")
def get_budget(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    return _budget_payload(db, project_id)


@router.patch(BASE + "/budget")
def update_budget(project_id: int, body: BudgetUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    budget = _get_budget(db, project_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(budget, field, value)
    db.commit()
    return _budget_payload(db, project_id)


@router.post(BASE + "/budget/lines", status_code=201)
def add_budget_line(project_id: int, body: LineInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    _check_links(db, project_id, body.scene_id, body.shooting_day_id)
    line = BudgetLine(project_id=project_id, source="manual", **body.model_dump())
    db.add(line)
    db.commit()
    db.refresh(line)
    return _line_dict(line)


@router.patch(BASE + "/budget/lines/{line_id}")
def update_budget_line(project_id: int, line_id: int, body: LineUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    line = db.query(BudgetLine).filter(BudgetLine.id == line_id, BudgetLine.project_id == project_id).first()
    if line is None:
        raise HTTPException(status_code=404, detail="Budget line not found.")
    updates = body.model_dump(exclude_unset=True)
    _check_links(db, project_id, updates.get("scene_id"), updates.get("shooting_day_id"))
    for field, value in updates.items():
        if value is None and field not in ("scene_id", "shooting_day_id"):
            continue
        setattr(line, field, value)
    db.commit()
    db.refresh(line)
    return _line_dict(line)


@router.delete(BASE + "/budget/lines/{line_id}", status_code=204)
def delete_budget_line(project_id: int, line_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    line = db.query(BudgetLine).filter(BudgetLine.id == line_id, BudgetLine.project_id == project_id).first()
    if line is None:
        raise HTTPException(status_code=404, detail="Budget line not found.")
    db.delete(line)
    db.commit()
    return Response(status_code=204)


@router.post(BASE + "/budget/starter-lines")
def add_starter_lines(project_id: int, db: DbDep, user: CurrentUserDep):
    """Adds empty (cost 0) lines per department and location for you to fill in. No prices are invented."""
    _owned_project(db, project_id, user)
    day_count = max(db.query(ShootingDay).filter(ShootingDay.project_id == project_id).count(), 1)
    existing = {row.description for row in db.query(BudgetLine).filter(BudgetLine.project_id == project_id)}
    wanted = [(dep, desc, unit, day_count if scales else 1) for dep, desc, unit, scales in STARTER_LINES]
    locations = sorted({(s.location or "").strip() for s in _latest_scenes(db, project_id) if (s.location or "").strip()})
    wanted += [("Locations", f"Location fee: {loc}"[:300], "location", 1) for loc in locations]
    added = 0
    for department, description, unit, quantity in wanted:
        if description in existing:
            continue
        db.add(
            BudgetLine(
                project_id=project_id,
                department=department,
                description=description,
                unit=unit,
                quantity=quantity,
                unit_cost_minor=0,
                status="estimate",
                source="starter",
            )
        )
        added += 1
    db.commit()
    return {"added": added}


# ---------- schedule ----------
@router.get(BASE + "/schedule")
def get_schedule(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    return _schedule_payload(db, project_id)


@router.post(BASE + "/schedule/suggest")
def suggest_schedule_route(project_id: int, body: SuggestInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes = _latest_scenes(db, project_id)
    if not scenes:
        raise HTTPException(status_code=409, detail="Run the script breakdown first (Pre-production, Breakdown).")
    existing = db.query(ShootingDay).filter(ShootingDay.project_id == project_id).all()
    if existing and not body.replace:
        raise HTTPException(
            status_code=409,
            detail="A schedule already exists. Rebuilding deletes its call sheets and day reports.",
        )
    for day in existing:
        _delete_day(db, day)
    db.flush()
    plan = suggest_schedule(
        [
            {
                "id": s.id,
                "scene_number": s.scene_number,
                "location": s.location,
                "day_night": s.day_night,
                "pages": _scene_pages(s),
            }
            for s in scenes
        ],
        body.max_pages_per_day,
    )
    for item in plan:
        day = ShootingDay(
            project_id=project_id,
            day_number=item["day_number"],
            location=str(item["location"]).title()[:200],
            call_time="07:00" if item["day_night"] == "day" else "18:00",  # editable defaults
        )
        db.add(day)
        db.flush()
        for position, scene_id in enumerate(item["scene_ids"]):
            db.add(ShootingDayScene(shooting_day_id=day.id, scene_id=scene_id, position=position))
    db.commit()
    return _schedule_payload(db, project_id)


@router.post(BASE + "/schedule/days", status_code=201)
def add_day(project_id: int, body: DayInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    last = db.query(func.max(ShootingDay.day_number)).filter(ShootingDay.project_id == project_id).scalar() or 0
    day = ShootingDay(project_id=project_id, day_number=last + 1, **body.model_dump())
    db.add(day)
    db.commit()
    return _schedule_payload(db, project_id)


@router.patch(BASE + "/schedule/days/{day_id}")
def update_day(project_id: int, day_id: int, body: DayUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field != "shoot_date":
            continue
        setattr(day, field, value)
    db.commit()
    return _schedule_payload(db, project_id)


@router.delete(BASE + "/schedule/days/{day_id}", status_code=204)
def delete_day(project_id: int, day_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    _delete_day(db, _day_or_404(db, project_id, day_id))
    db.commit()
    return Response(status_code=204)


@router.put(BASE + "/schedule/days/{day_id}/scenes")
def set_day_scenes(project_id: int, day_id: int, body: DayScenesInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    ids = body.scene_ids
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=422, detail="Duplicate scene ids.")
    if ids:
        found = {
            row[0]
            for row in db.query(ProductionBreakdownScene.id).filter(
                ProductionBreakdownScene.project_id == project_id, ProductionBreakdownScene.id.in_(ids)
            )
        }
        if found != set(ids):
            raise HTTPException(status_code=422, detail="Some scenes do not belong to this project.")
        other_days = [
            row[0]
            for row in db.query(ShootingDay.id).filter(ShootingDay.project_id == project_id, ShootingDay.id != day.id)
        ]
        if other_days:  # a scene lives on one day at a time: moving it removes it elsewhere
            db.query(ShootingDayScene).filter(
                ShootingDayScene.shooting_day_id.in_(other_days), ShootingDayScene.scene_id.in_(ids)
            ).delete(synchronize_session=False)
    db.query(ShootingDayScene).filter(ShootingDayScene.shooting_day_id == day.id).delete(synchronize_session=False)
    for position, scene_id in enumerate(ids):
        db.add(ShootingDayScene(shooting_day_id=day.id, scene_id=scene_id, position=position))
    db.commit()
    return _schedule_payload(db, project_id)


# ---------- call sheet and day report ----------
def _day_document(db: DbDep, project: Project, day: ShootingDay, model, defaults: dict[str, Any]) -> dict[str, Any]:
    row = db.query(model).filter(model.shooting_day_id == day.id).first()
    payload = _schedule_payload(db, project.id)
    day_info = next((d for d in payload["days"] if d["id"] == day.id), _day_core(day))
    return {
        "project_title": project.title,
        "day": day_info,
        "data": {**defaults, **(row.data if row else {})},
    }


def _save_day_document(db: DbDep, day: ShootingDay, model, data: dict[str, Any]) -> None:
    _json_size_ok(data)
    row = db.query(model).filter(model.shooting_day_id == day.id).first()
    if row is None:
        db.add(model(shooting_day_id=day.id, data=data))
    else:
        row.data = data
    db.commit()


@router.get(BASE + "/schedule/days/{day_id}/call-sheet")
def get_call_sheet(project_id: int, day_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    return _day_document(db, project, day, CallSheet, CALL_SHEET_DEFAULTS)


@router.put(BASE + "/schedule/days/{day_id}/call-sheet")
def save_call_sheet(project_id: int, day_id: int, body: JsonDataInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    _save_day_document(db, day, CallSheet, body.data)
    return _day_document(db, project, day, CallSheet, CALL_SHEET_DEFAULTS)


@router.get(BASE + "/schedule/days/{day_id}/report")
def get_day_report(project_id: int, day_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    return _day_document(db, project, day, DayReport, DAY_REPORT_DEFAULTS)


@router.put(BASE + "/schedule/days/{day_id}/report")
def save_day_report(project_id: int, day_id: int, body: JsonDataInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    day = _day_or_404(db, project_id, day_id)
    _save_day_document(db, day, DayReport, body.data)
    return _day_document(db, project, day, DayReport, DAY_REPORT_DEFAULTS)
