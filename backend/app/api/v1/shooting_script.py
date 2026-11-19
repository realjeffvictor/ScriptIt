import re
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from app.core.auth import CurrentUserDep, DbDep
from app.models.phase1 import User
from app.models.project import Project
from app.models.screenplay import Screenplay
from app.models.shooting_script import ScriptRevision
from app.services.script_pdf import render_pdf
from app.services.shooting_script import build_revision, number_scenes, revision_color

router = APIRouter(tags=["shooting-script"])
BASE = "/api/v1/projects/{project_id}/shooting-script"


class LockInput(BaseModel):
    reason: str = Field(default="Original locked script", max_length=500)


class RevisionInput(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _working_script(db: DbDep, project_id: int) -> Screenplay | None:
    return db.query(Screenplay).filter(Screenplay.project_id == project_id).first()


def _heading_count(elements: list[dict[str, Any]]) -> int:
    return sum(1 for e in elements if e.get("type") == "scene_heading")


def _revisions(db: DbDep, project_id: int) -> list[ScriptRevision]:
    return (
        db.query(ScriptRevision)
        .filter(ScriptRevision.project_id == project_id)
        .order_by(ScriptRevision.revision_number.asc())
        .all()
    )


def _summary(db: DbDep, revision: ScriptRevision) -> dict[str, Any]:
    author = db.get(User, revision.created_by_id)
    return {
        "number": revision.revision_number,
        "color": revision.color,
        "reason": revision.reason,
        "created_at": revision.created_at.isoformat() if revision.created_at else None,
        "created_by": (author.name or author.email) if author else "Unknown",
        "stats": revision.stats or {},
    }


def _detail(db: DbDep, revision: ScriptRevision) -> dict[str, Any]:
    data = _summary(db, revision)
    data["scenes"] = [
        {"number": e.get("scene_number", ""), "text": e.get("text", ""), "omitted": bool(e.get("omitted"))}
        for e in revision.elements
        if e.get("type") == "scene_heading"
    ]
    return data


@router.get(BASE)
def shooting_script_state(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    revisions = _revisions(db, project_id)
    screenplay = _working_script(db, project_id)
    working = screenplay.elements if screenplay else []
    if not revisions:
        return {
            "locked": False,
            "working_scene_count": _heading_count(working),
            "next_color": revision_color(0),
            "current": None,
            "pending": None,
            "revisions": [],
        }
    current = revisions[-1]
    pending = build_revision(current.elements, working)[1] if screenplay else None
    return {
        "locked": True,
        "working_scene_count": _heading_count(working),
        "next_color": revision_color(current.revision_number + 1),
        "current": _summary(db, current),
        "pending": pending,
        "revisions": [_summary(db, r) for r in reversed(revisions)],
    }


@router.post(BASE + "/lock", status_code=201)
def lock_script(project_id: int, body: LockInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    if db.query(ScriptRevision).filter(ScriptRevision.project_id == project_id).first():
        raise HTTPException(status_code=409, detail="The script is already locked.")
    screenplay = _working_script(db, project_id)
    if screenplay is None or _heading_count(screenplay.elements) == 0:
        raise HTTPException(status_code=422, detail="Add at least one scene heading to the screenplay before locking.")
    revision = ScriptRevision(
        project_id=project_id,
        revision_number=0,
        color=revision_color(0),
        reason=body.reason.strip() or "Original locked script",
        elements=number_scenes(screenplay.elements),
        title_page=dict(screenplay.title_page or {}),
        settings=dict(screenplay.settings or {}),
        stats={"changed_lines": 0, "new_scenes": 0, "omitted_scenes": 0, "deleted_lines": 0},
        created_by_id=user.id,
    )
    db.add(revision)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="The script is already locked.")
    db.refresh(revision)
    return _detail(db, revision)


@router.post(BASE + "/revisions", status_code=201)
def issue_revision(project_id: int, body: RevisionInput, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    reason = body.reason.strip()
    if len(reason) < 3:
        raise HTTPException(status_code=422, detail="Please give a reason for this revision.")
    revisions = _revisions(db, project_id)
    if not revisions:
        raise HTTPException(status_code=409, detail="Lock the script first.")
    latest = revisions[-1]
    screenplay = _working_script(db, project_id)
    if screenplay is None:
        raise HTTPException(status_code=422, detail="There is no screenplay to revise.")
    elements, stats = build_revision(latest.elements, screenplay.elements)
    if not any(stats.values()):
        raise HTTPException(
            status_code=409,
            detail=f"No changes since the {latest.color} revision (#{latest.revision_number}).",
        )
    number = latest.revision_number + 1
    revision = ScriptRevision(
        project_id=project_id,
        revision_number=number,
        color=revision_color(number),
        reason=reason,
        elements=elements,
        title_page=dict(screenplay.title_page or {}),
        settings=dict(screenplay.settings or {}),
        stats=stats,
        created_by_id=user.id,
    )
    db.add(revision)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Another revision was just issued. Reload and try again.")
    db.refresh(revision)
    return _detail(db, revision)


def _revision_or_404(db: DbDep, project_id: int, number: int) -> ScriptRevision:
    revision = (
        db.query(ScriptRevision)
        .filter(ScriptRevision.project_id == project_id, ScriptRevision.revision_number == number)
        .first()
    )
    if revision is None:
        raise HTTPException(status_code=404, detail="Revision not found.")
    return revision


@router.get(BASE + "/revisions/{number}")
def get_revision(project_id: int, number: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    return _detail(db, _revision_or_404(db, project_id, number))


@router.get(BASE + "/revisions/{number}/pdf")
def revision_pdf(project_id: int, number: int, db: DbDep, user: CurrentUserDep, revised_only: bool = False):
    project = _owned_project(db, project_id, user)
    revision = _revision_or_404(db, project_id, number)
    pdf = render_pdf(
        revision.elements,
        revision.title_page or {},
        project.title,
        revision.revision_number,
        revision.color,
        revision.created_at,
        revised_only,
    )
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", project.title).strip("_") or "script"
    filename = f"{name}_{revision.color.replace(' ', '_')}_rev{revision.revision_number}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
