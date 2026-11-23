import io
import logging
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.core.auth import CurrentUserDep, DbDep
from app.models.preproduction import ProductionBreakdownScene
from app.models.production_planning import BudgetLine, CallSheet, ProductionBudget, ShootingDay, ShootingDayScene
from app.models.project import Project
from app.models.screenplay import Screenplay
from app.models.shooting_script import ScriptRevision
from app.models.storyboard import Shot, StoryboardFrame, StoryboardImage
from app.services.image_gen import image_path
from app.services.package_pdf import prepare_image, storyboard_pdf, tables_pdf
from app.services.planning import line_total_minor, summarize_budget
from app.services.script_analysis import analyse_script, eighths_text
from app.services.script_pdf import render_pdf
from app.services.shooting_script import number_scenes

router = APIRouter(tags=["production-package"])
log = logging.getLogger(__name__)
BASE = "/api/v1/projects/{project_id}/production-package"
MAX_FRAMES = 200

COMPONENTS = [
    ("script", "Shooting script", "01-shooting-script.pdf"),
    ("scene-summary", "Scene summary", "02-scene-summary.pdf"),
    ("cast-list", "Cast list", "03-cast-list.pdf"),
    ("location-list", "Location list", "04-location-list.pdf"),
    ("shot-list", "Shot list", "05-shot-list.pdf"),
    ("storyboard", "Storyboard", "06-storyboard.pdf"),
    ("schedule", "Shooting schedule", "07-shooting-schedule.pdf"),
    ("call-sheets", "Call sheets", "08-call-sheets.pdf"),
    ("budget", "Budget", "09-budget.pdf"),
]
KEYS = {key for key, _label, _file in COMPONENTS}


class PackageInput(BaseModel):
    selection: list[str] = Field(min_length=1, max_length=20)
    include_rejected_shots: bool = False


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _script_source(db: DbDep, project_id: int):
    revision = (
        db.query(ScriptRevision)
        .filter(ScriptRevision.project_id == project_id)
        .order_by(ScriptRevision.revision_number.desc())
        .first()
    )
    if revision is not None:
        label = f"{revision.color} revision #{revision.revision_number}"
        return list(revision.elements or []), dict(revision.title_page or {}), label, revision
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project_id).first()
    elements = number_scenes(list(screenplay.elements)) if screenplay and screenplay.elements else []
    return elements, dict(screenplay.title_page or {}) if screenplay else {}, "working script (not locked)", None


def _gather(db: DbDep, project: Project, include_rejected: bool = False) -> dict[str, Any]:
    pid = project.id
    elements, title_page, label, revision = _script_source(db, pid)
    analysis = analyse_script(elements) if elements else None
    scenes = analysis["scenes"] if analysis else []
    order = {scene["ref"]: i for i, scene in enumerate(scenes)}

    shot_query = db.query(Shot).filter(Shot.project_id == pid)
    if not include_rejected:
        shot_query = shot_query.filter(Shot.status != "rejected")
    shots = shot_query.all()
    shots.sort(key=lambda s: (order.get(s.scene_ref, 10**6), s.shot_number, s.id))

    frames = (
        db.query(StoryboardFrame).filter(StoryboardFrame.project_id == pid)
        .order_by(StoryboardFrame.position.asc(), StoryboardFrame.id.asc()).all()
    )
    images = {i.id: i for i in db.query(StoryboardImage).filter(StoryboardImage.project_id == pid)}

    days = db.query(ShootingDay).filter(ShootingDay.project_id == pid).order_by(ShootingDay.day_number.asc()).all()
    day_ids = [d.id for d in days]
    links = (
        db.query(ShootingDayScene).filter(ShootingDayScene.shooting_day_id.in_(day_ids))
        .order_by(ShootingDayScene.position.asc(), ShootingDayScene.id.asc()).all()
        if day_ids else []
    )
    breakdown = {s.id: s for s in db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.project_id == pid)}
    day_scenes: dict[int, list[Any]] = {d.id: [] for d in days}
    for link in links:
        scene = breakdown.get(link.scene_id)
        if scene is not None:
            day_scenes[link.shooting_day_id].append(scene)
    call_sheets = (
        {c.shooting_day_id: (c.data or {}) for c in db.query(CallSheet).filter(CallSheet.shooting_day_id.in_(day_ids))}
        if day_ids else {}
    )

    budget = db.query(ProductionBudget).filter(ProductionBudget.project_id == pid).first()
    lines = db.query(BudgetLine).filter(BudgetLine.project_id == pid).order_by(BudgetLine.id.asc()).all()
    currency = budget.currency if budget else "NGN"

    approved = sum(1 for s in shots if s.status == "approved")
    with_image = sum(1 for f in frames if f.selected_image_id in images)
    from_script = ", from the working script (not locked)" if revision is None else ""
    have_scenes = bool(scenes)
    state = {
        "script": (revision is not None, label if revision else "Lock the script on the Shooting Script page first."),
        "scene-summary": (have_scenes, f"{len(scenes)} scenes{from_script}" if have_scenes else "The script has no scene headings yet."),
        "cast-list": (have_scenes, f"{len(analysis['cast'])} characters{from_script}" if analysis and have_scenes else "The script has no scene headings yet."),
        "location-list": (have_scenes, f"{len(analysis['locations'])} locations{from_script}" if analysis and have_scenes else "The script has no scene headings yet."),
        "shot-list": (bool(shots), f"{len(shots)} shots, {approved} approved" if shots else "No shots yet. Add them in the Shot List."),
        "storyboard": (bool(frames), f"{len(frames)} frames, {with_image} with images" if frames else "No frames yet. Create them in the Storyboard."),
        "schedule": (bool(days), f"{len(days)} shooting days" if days else "No shooting days yet. Create them under Production planning."),
        "call-sheets": (bool(days), f"{len(days)} days, {len(call_sheets)} with saved details" if days else "No shooting days yet."),
        "budget": (bool(lines), f"{len(lines)} lines in {currency}" if lines else "No budget lines yet."),
    }
    return {
        "analysis": analysis, "title_page": title_page, "script_label": label, "revision": revision,
        "shots": shots, "frames": frames, "images": images, "days": days, "day_scenes": day_scenes,
        "call_sheets": call_sheets, "budget": budget, "lines": lines, "currency": currency, "state": state,
    }


# ---------- helpers ----------
def _subtitle(project: Project, data: dict[str, Any]) -> str:
    return f"{project.title} | script: {data['script_label']} | prepared with ScriptIt"


def _money(minor: int, currency: str) -> str:
    return f"{currency} {minor / 100:,.2f}"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)):
        return "; ".join(part for part in (_text(v) for v in value) if part)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {_text(v)}" for k, v in value.items() if _text(v))
    return str(value)


def _counts(values: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for value in values:
        key = value or "Unspecified"
        out[key] = out.get(key, 0) + 1
    return out


# ---------- builders ----------
def _build_script(data: dict[str, Any], project: Project) -> bytes:
    rev = data["revision"]
    return render_pdf(rev.elements, rev.title_page or {}, project.title, rev.revision_number, rev.color, rev.created_at, False)


def _build_scene_summary(data: dict[str, Any], project: Project) -> bytes:
    analysis = data["analysis"]
    rows = [
        [s["ref"], s["heading"], s["ie"], s["location"].title(), s["day_night"], s["page"] or "",
         eighths_text(s["eighths"]), len(s["speakers"])]
        for s in analysis["scenes"]
    ]
    summary = [[f"Time: {k}", v] for k, v in sorted(_counts([s["day_night"] for s in analysis["scenes"]]).items())]
    summary += [[f"Setting: {k}", v] for k, v in sorted(_counts([s["ie"] for s in analysis["scenes"]]).items())]
    return tables_pdf(
        f"{project.title}: Scene summary", _subtitle(project, data),
        [
            {"note": f"{len(rows)} scenes, about {eighths_text(analysis['total_eighths'])} pages in all (approximate, measured from the script layout).",
             "headers": ["Scene", "Heading", "INT/EXT", "Location", "Day/Night", "Page", "Length (pages)", "Speakers"],
             "rows": rows, "weights": [0.7, 4.5, 0.9, 2.5, 1, 0.7, 1.2, 0.9]},
            {"heading": "Summary", "headers": ["Group", "Scenes"], "rows": summary, "weights": [3, 1]},
        ],
    )


def _build_cast(data: dict[str, Any], project: Project) -> bytes:
    rows = [[c["id"], c["name"], len(c["scenes"]), c["lines"], ", ".join(c["scenes"]), ""] for c in data["analysis"]["cast"]]
    return tables_pdf(
        f"{project.title}: Cast list", _subtitle(project, data),
        [{"note": "Cast IDs follow first appearance in the script. Write the actor's name in the last column.",
          "headers": ["ID", "Character", "Scenes", "Dialogue lines", "Scene numbers", "Actor"],
          "rows": rows, "weights": [0.5, 2, 0.8, 1, 4, 2]}],
    )


def _build_locations(data: dict[str, Any], project: Project) -> bytes:
    rows = [
        [p["location"].title(), "/".join(p["ie"]), len(p["scenes"]), ", ".join(p["scenes"]), p["day"], p["night"], eighths_text(p["eighths"])]
        for p in data["analysis"]["locations"]
    ]
    return tables_pdf(
        f"{project.title}: Location list", _subtitle(project, data),
        [{"note": "Locations are grouped from scene headings. Page lengths are approximate.",
          "headers": ["Location", "INT/EXT", "Scenes", "Scene numbers", "Day", "Night", "Approx. pages"],
          "rows": rows, "weights": [3, 1, 0.8, 4, 0.6, 0.7, 1.2]}],
    )


def _build_shots(data: dict[str, Any], project: Project) -> bytes:
    known = {s["ref"] for s in data["analysis"]["scenes"]} if data["analysis"] else set()
    groups: list[tuple[str, str, list[Any]]] = []
    for shot in data["shots"]:
        if not groups or groups[-1][0] != shot.scene_ref:
            groups.append((shot.scene_ref, shot.scene_heading, []))
        groups[-1][2].append(shot)
    sections = []
    for ref, heading, shots in groups:
        title = f"Scene {ref}: {heading}" + ("" if ref in known else " (this scene is no longer in the script)")
        rows = [
            [f"{ref}-{s.shot_number}", s.shot_size, s.camera_angle, s.camera_movement, s.subject, s.lens,
             s.duration_seconds or "", (s.purpose + ("\n" + s.action if s.action else "")).strip(), s.status]
            for s in shots
        ]
        sections.append({
            "heading": title,
            "headers": ["Shot", "Size", "Angle", "Movement", "Subject", "Lens", "Secs", "Purpose / action", "Status"],
            "rows": rows, "weights": [0.7, 1.3, 1.1, 1.1, 2, 0.9, 0.6, 3.6, 0.9],
        })
    return tables_pdf(f"{project.title}: Shot list", _subtitle(project, data), sections)


def _build_storyboard(data: dict[str, Any], project: Project) -> bytes:
    frames_out = []
    for frame in data["frames"][:MAX_FRAMES]:
        item = {k: getattr(frame, k) for k in (
            "scene_ref", "status", "camera_framing", "visual_description", "character_positioning",
            "environment", "lighting", "action", "audio_ref", "directors_note")}
        image = data["images"].get(frame.selected_image_id) if frame.selected_image_id else None
        path = image_path(project.id, image.filename) if image else None
        item["image"] = prepare_image(path) if path else None
        if image and item["image"] is None:
            item["image_note"] = "(The image file could not be read.)"
        frames_out.append(item)
    subtitle = _subtitle(project, data)
    if len(data["frames"]) > MAX_FRAMES:
        subtitle += f" | first {MAX_FRAMES} frames only"
    return storyboard_pdf(f"{project.title}: Storyboard", subtitle, frames_out)


def _build_schedule(data: dict[str, Any], project: Project) -> bytes:
    rows = []
    for day in data["days"]:
        scenes = data["day_scenes"].get(day.id, [])
        pages = sum(
            (s.page_end - s.page_start + 1) if s.page_start and s.page_end and s.page_end >= s.page_start else 1
            for s in scenes
        )
        rows.append([
            day.day_number, str(day.shoot_date or ""), day.location, day.call_time, day.wrap_time,
            "\n".join(f"Sc {s.scene_number}: {s.heading}" for s in scenes), pages if scenes else "", day.status,
        ])
    return tables_pdf(
        f"{project.title}: Shooting schedule", _subtitle(project, data),
        [{"note": "Page counts are whole-page estimates from the breakdown.",
          "headers": ["Day", "Date", "Location", "Call", "Wrap", "Scenes", "Pages", "Status"],
          "rows": rows, "weights": [0.5, 1.1, 2, 0.7, 0.7, 5, 0.6, 0.9]}],
    )


def _build_call_sheets(data: dict[str, Any], project: Project) -> bytes:
    sections = []
    for index, day in enumerate(data["days"]):
        scenes = data["day_scenes"].get(day.id, [])
        sheet = data["call_sheets"].get(day.id, {})
        title = f"Day {day.day_number} | {day.shoot_date or 'date not set'} | {day.location or 'location not set'} | Call {day.call_time or '-'}"
        sections.append({
            "heading": title, "page_break_before": index > 0,
            "headers": ["Scene", "Heading"],
            "rows": [[s.scene_number, s.heading] for s in scenes] or [["", "No scenes scheduled"]],
            "weights": [1, 7],
        })
        fields = [
            ("Crew call", sheet.get("crew_call")), ("Weather", sheet.get("weather")),
            ("Nearest hospital or clinic", sheet.get("nearest_hospital")), ("Parking and base camp", sheet.get("parking")),
            ("Emergency contact", sheet.get("emergency_contact")), ("Cast calls", sheet.get("cast_calls")),
            ("Department notes", sheet.get("department_notes")),
        ]
        rows = [[label, _text(value)] for label, value in fields if _text(value)]
        if rows:
            sections.append({"headers": ["Field", "Details"], "rows": rows, "weights": [2, 6]})
    return tables_pdf(f"{project.title}: Call sheets", _subtitle(project, data), sections)


def _build_budget(data: dict[str, Any], project: Project) -> bytes:
    currency = data["currency"]
    budget = data["budget"]
    percent = budget.contingency_percent if budget else 10.0
    lines = sorted(data["lines"], key=lambda l: (l.department.lower(), l.id))
    dicts = [
        {"department": l.department, "quantity": l.quantity, "unit_cost_minor": l.unit_cost_minor,
         "status": l.status, "scene_id": l.scene_id, "shooting_day_id": l.shooting_day_id}
        for l in lines
    ]
    summary = summarize_budget(dicts, percent, len(data["days"]))
    rows = [
        [l.department, l.description, f"{l.quantity:g}", l.unit, _money(l.unit_cost_minor, currency),
         _money(line_total_minor(l.quantity, l.unit_cost_minor), currency), l.status]
        for l in lines
    ]
    totals = [
        ["Subtotal", _money(summary["subtotal_minor"], currency)],
        [f"Contingency ({percent:g}%)", _money(summary["contingency_minor"], currency)],
        ["Total", _money(summary["total_minor"], currency)],
        ["Quoted or confirmed", _money(summary["confirmed_minor"], currency)],
        ["Still estimates", _money(summary["estimated_minor"], currency)],
    ]
    if summary["average_per_shooting_day_minor"] is not None:
        totals.append(["Average per shooting day", _money(summary["average_per_shooting_day_minor"], currency)])
    totals += [[f"Department: {k}", _money(v, currency)] for k, v in sorted(summary["by_department"].items())]
    return tables_pdf(
        f"{project.title}: Budget ({currency})", _subtitle(project, data),
        [
            {"note": "Lines marked 'estimate' are estimates, not confirmed quotations.",
             "headers": ["Department", "Description", "Qty", "Unit", "Unit cost", "Total", "Status"],
             "rows": rows, "weights": [1.6, 3.5, 0.7, 0.8, 1.5, 1.5, 0.9]},
            {"heading": "Summary", "headers": ["Item", "Amount"], "rows": totals, "weights": [3, 2]},
        ],
    )


BUILDERS = {
    "script": _build_script, "scene-summary": _build_scene_summary, "cast-list": _build_cast,
    "location-list": _build_locations, "shot-list": _build_shots, "storyboard": _build_storyboard,
    "schedule": _build_schedule, "call-sheets": _build_call_sheets, "budget": _build_budget,
}


def _readme(project: Project, data: dict[str, Any], built: list[tuple[str, str]], missing: list[str]) -> str:
    lines = [
        f"{project.title}: production package",
        f"Created {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC with ScriptIt",
        f"Script source: {data['script_label']}",
        "",
        "Included:",
    ]
    lines += [f"  {filename}  ({label})" for filename, label in built] or ["  (nothing)"]
    if missing:
        lines += ["", "Not included:"] + [f"  {item}" for item in missing]
    lines += [
        "", "Notes:",
        "  Scene lengths are approximate, measured in eighths of a page from the script layout.",
        "  Budget lines marked 'estimate' are estimates, not confirmed quotations.",
        "  Shots and storyboard images marked as suggestions or AI-made are proposals until the director approves them.",
    ]
    if data["revision"] is None:
        lines.append("  The script was not locked, so scene numbers in this package may change if scenes are added or removed.")
    return "\n".join(lines) + "\n"


# ---------- routes ----------
@router.get(BASE)
def package_status(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    data = _gather(db, project)
    return {
        "script_label": data["script_label"],
        "locked": data["revision"] is not None,
        "components": [
            {"key": key, "label": label, "file": filename, "ready": data["state"][key][0], "detail": data["state"][key][1]}
            for key, label, filename in COMPONENTS
        ],
    }


@router.post(BASE)
def export_package(project_id: int, body: PackageInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    unknown = [key for key in body.selection if key not in KEYS]
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown package parts: {', '.join(unknown)}.")
    data = _gather(db, project, body.include_rejected_shots)
    files: list[tuple[str, str, bytes]] = []
    missing: list[str] = []
    for key, label, filename in COMPONENTS:
        if key not in body.selection:
            continue
        ready, detail = data["state"][key]
        if not ready:
            missing.append(f"{label}: {detail}")
            continue
        try:
            files.append((filename, label, BUILDERS[key](data, project)))
        except Exception:
            log.exception("Could not build package part %s", key)
            missing.append(f"{label}: could not be created. See the server log.")
    if not files:
        raise HTTPException(status_code=409, detail="Nothing could be built. " + " ".join(missing))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", _readme(project, data, [(f, l) for f, l, _ in files], missing))
        for filename, _label, content in files:
            archive.writestr(filename, content)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", project.title).strip("_") or "project"
    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}_production_package.zip"'},
    )
