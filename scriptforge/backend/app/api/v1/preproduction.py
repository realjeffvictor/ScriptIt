import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from app.core.auth import CurrentUserDep, DbDep
from app.core.config import settings
from app.models.preproduction import (
    ProductionActivityLog,
    ProductionBreakdownScene,
    ProductionComment,
    ProductionInvitation,
    ProductionTeamMember,
    ROLE_DEFAULT_PERMISSIONS,
)
from app.models.project import Project
from app.models.screenplay import Screenplay, ScreenplayVersion

router = APIRouter(tags=["preproduction"])


class TeamInviteInput(BaseModel):
    email: EmailStr
    role: str = "Producer"
    message: str = Field(default="", max_length=2000)
    permissions: dict[str, str] = Field(default_factory=dict)


class TeamMemberUpdate(BaseModel):
    role: str | None = None
    permissions: dict[str, str] | None = None
    status: Literal["active", "revoked", "paused"] | None = None


class BreakdownAnalyzeInput(BaseModel):
    version_id: int | None = None


class BreakdownUpdate(BaseModel):
    status: Literal["not-started", "ai-suggested", "in-review", "approved"] | None = None
    approval_state: Literal["pending", "approved", "rejected", "needs-review"] | None = None
    elements: dict[str, Any] | None = None
    description: str | None = None


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _role_permissions(role: str) -> dict[str, str]:
    role_name = role.strip() or "Producer"
    permissions = dict(ROLE_DEFAULT_PERMISSIONS.get(role_name, ROLE_DEFAULT_PERMISSIONS["Producer"]))
    # keep everything explicit while allowing later customisation
    return permissions


def _scene_guess_heading(element: dict[str, Any]) -> str:
    text = str(element.get("text") or "").strip()
    if not text:
        return "INT. UNKNOWN - DAY"
    return text


def _extract_scene_heading_and_time(heading: str) -> tuple[str, str | None, str]:
    text = heading.strip()
    location = text
    time_of_day = None
    day_night = "day"
    match = re.search(r"\b(?:INT\.|EXT\.|INT/EXT\.|EST\.|I/E\.)\s*([^\-]+?)(?:\s+-\s+(DAY|NIGHT|DAWN|DUSK|SUNSET|MORNING|AFTERNOON))?\s*$", text, flags=re.IGNORECASE)
    if match:
        location = match.group(1).strip()
        time_of_day = match.group(2).upper() if match.group(2) else None
    if time_of_day and time_of_day.lower() in {"night", "dawn", "dusk", "sunset"}:
        day_night = "night"
    if time_of_day and time_of_day.lower() in {"day", "morning", "afternoon"}:
        day_night = "day"
    return location, time_of_day, day_night


def _parse_scene_elements(version_elements: list[dict[str, Any]], scene_start: int, scene_end: int) -> dict[str, Any]:
    scene_slice = version_elements[scene_start:scene_end]
    scene_texts = [str(item.get("text", "")).strip() for item in scene_slice if str(item.get("text", "")).strip()]
    heading = next((item for item in scene_slice if item.get("type") == "scene_heading"), {})
    heading_text = _scene_guess_heading(heading)
    location, time_of_day, day_night = _extract_scene_heading_and_time(heading_text)
    characters = []
    for item in scene_slice:
        item_type = item.get("type")
        if item_type in {"character", "dialogue"}:
            text = str(item.get("text", "")).strip()
            if text and text not in characters:
                characters.append(text)
    safety_flags = []
    text_blob = " ".join(scene_texts).lower()
    for keyword in ["gun", "weapon", "fire", "explosion", "stunt", "chase", "knife", "water", "height", "cliff", "animal", "child", "intimacy", "nude", "vehicle", "driving"]:
        if keyword in text_blob:
            safety_flags.append(keyword)
    elements = [
        {"name": "Scene heading", "category": "location", "quantity": 1, "description": heading_text, "status": "confirmed", "source": "manual", "notes": "Scene heading"},
        {"name": "Cast", "category": "cast", "quantity": len(characters), "description": ", ".join(characters) or "Unspecified", "status": "suggested", "source": "manual", "notes": "Detected from character cues"},
    ]
    if safety_flags:
        elements.append({
            "name": "Safety review",
            "category": "safety",
            "quantity": 1,
            "description": "Requires qualified professional and safety review.",
            "status": "needs-confirmation",
            "source": "ai",
            "notes": "Flagged for safety review: " + ", ".join(safety_flags),
            "quoted_text": heading_text,
        })
    return {
        "heading": heading_text,
        "location": location,
        "time_of_day": time_of_day,
        "day_night": day_night,
        "description": " ".join(scene_texts[:5]) or heading_text,
        "cast_count": len(characters),
        "safety_flags": safety_flags,
        "elements": elements,
        "characters": characters,
    }


def _latest_screenplay_version(db: DbDep, project: Project) -> ScreenplayVersion | None:
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        return None
    return db.query(ScreenplayVersion).filter(ScreenplayVersion.screenplay_id == screenplay.id).order_by(ScreenplayVersion.created_at.desc()).first()


def _breakdown_scene_summary(scene: ProductionBreakdownScene) -> dict[str, Any]:
    return {
        "id": scene.id,
        "scene_number": scene.scene_number,
        "heading": scene.heading,
        "location": scene.location,
        "time_of_day": scene.time_of_day,
        "day_night": scene.day_night,
        "page_start": scene.page_start,
        "page_end": scene.page_end,
        "description": scene.description,
        "cast_count": scene.cast_count,
        "status": scene.status,
        "approval_state": scene.approval_state,
        "elements": scene.elements,
    }


@router.get("/api/v1/projects/{project_id}/production")
def get_production_dashboard(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    version = _latest_screenplay_version(db, project)
    scenes = db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.project_id == project.id).order_by(ProductionBreakdownScene.scene_number.asc()).all()
    team = db.query(ProductionTeamMember).filter(ProductionTeamMember.project_id == project.id).order_by(ProductionTeamMember.created_at.desc()).all()
    activity = db.query(ProductionActivityLog).filter(ProductionActivityLog.project_id == project.id).order_by(ProductionActivityLog.created_at.desc()).limit(20).all()
    return {
        "project_id": project.id,
        "project_title": project.title,
        "selected_version_id": version.id if version else None,
        "selected_version_label": version.label if version else None,
        "scene_count": len(scenes),
        "approved_scene_count": sum(1 for scene in scenes if scene.approval_state == "approved"),
        "team": [{
            "id": member.id,
            "email": member.email,
            "role": member.role,
            "permissions": member.permissions,
            "status": member.status,
            "last_active_at": member.last_active_at,
        } for member in team],
        "scenes": [_breakdown_scene_summary(scene) for scene in scenes],
        "activity": [{
            "id": item.id,
            "action": item.action,
            "details": item.details,
            "actor_email": item.actor_email,
            "created_at": item.created_at.isoformat(),
        } for item in activity],
    }


@router.get("/api/v1/projects/{project_id}/production/team")
def list_team(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    team = db.query(ProductionTeamMember).filter(ProductionTeamMember.project_id == project_id).all()
    invites = db.query(ProductionInvitation).filter(ProductionInvitation.project_id == project_id).all()
    return {
        "members": [{
            "id": item.id,
            "email": item.email,
            "role": item.role,
            "permissions": item.permissions,
            "status": item.status,
            "last_active_at": item.last_active_at,
        } for item in team],
        "invitations": [{
            "id": item.id,
            "email": item.email,
            "role": item.role,
            "status": item.status,
            "message": item.message,
            "permissions": item.permissions,
            "created_at": item.created_at.isoformat(),
        } for item in invites],
    }


@router.post("/api/v1/projects/{project_id}/production/team/invitations")
def invite_team_member(project_id: int, body: TeamInviteInput, request: Request, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    email = str(body.email).strip().lower()
    token = secrets.token_urlsafe(48)
    permissions = _role_permissions(body.role)
    if body.permissions:
        for key, value in body.permissions.items():
            permissions[str(key)] = str(value)
    invitation = ProductionInvitation(
        project_id=project_id,
        email=email,
        role=body.role,
        message=body.message,
        permissions=permissions,
        token_hash=_hash(token),
        status="pending",
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    invite_url = None if settings.SMTP_HOST and settings.SMTP_FROM_EMAIL else f"{settings.FRONTEND_URL.rstrip('/')}/production?token={token}&project={project_id}"
    return {
        "id": invitation.id,
        "email": invitation.email,
        "role": invitation.role,
        "status": invitation.status,
        "message": invitation.message,
        "permissions": invitation.permissions,
        "invite_url": invite_url,
    }


@router.patch("/api/v1/projects/{project_id}/production/team/{member_id}")
def update_team_member(project_id: int, member_id: int, body: TeamMemberUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    member = db.query(ProductionTeamMember).filter(ProductionTeamMember.id == member_id, ProductionTeamMember.project_id == project_id).first()
    if member is None:
        raise HTTPException(status_code=404, detail="Team member not found.")
    if body.role:
        member.role = body.role
        member.permissions = _role_permissions(body.role)
    if body.permissions:
        member.permissions = {**member.permissions, **{str(key): str(value) for key, value in body.permissions.items()}}
    if body.status:
        member.status = body.status
    db.commit()
    return {
        "id": member.id,
        "email": member.email,
        "role": member.role,
        "permissions": member.permissions,
        "status": member.status,
        "last_active_at": member.last_active_at,
    }


@router.get("/api/v1/projects/{project_id}/production/breakdown")
def list_breakdown(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes = db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.project_id == project_id).order_by(ProductionBreakdownScene.scene_number.asc()).all()
    return {"scenes": [_breakdown_scene_summary(scene) for scene in scenes]}


@router.post("/api/v1/projects/{project_id}/production/breakdown/analyse")
def analyse_breakdown(project_id: int, body: BreakdownAnalyzeInput, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    version = None
    if body.version_id is not None:
        version = db.query(ScreenplayVersion).filter(ScreenplayVersion.id == body.version_id).first()
        if version is None:
            raise HTTPException(status_code=404, detail="Script version not found.")
    else:
        version = _latest_screenplay_version(db, project)
    if version is None:
        raise HTTPException(status_code=409, detail="No screenplay version exists. Open the Screenplay editor first and save a version.")

    scene_starts = [index for index, item in enumerate(version.elements) if item.get("type") == "scene_heading"]
    if not scene_starts:
        raise HTTPException(status_code=409, detail="The selected script version does not contain scene headings to break down.")

    displayed = []
    for scene_index, start_index in enumerate(scene_starts):
        end_index = scene_starts[scene_index + 1] if scene_index + 1 < len(scene_starts) else len(version.elements)
        scene_slice = version.elements[start_index:end_index]
        scene_data = _parse_scene_elements(scene_slice, 0, len(scene_slice))
        scene_record = ProductionBreakdownScene(
            project_id=project.id,
            version_id=version.id,
            scene_number=len(displayed) + 1,
            heading=scene_data["heading"],
            location=scene_data["location"],
            time_of_day=scene_data["time_of_day"],
            day_night=scene_data["day_night"],
            description=scene_data["description"],
            cast_count=scene_data["cast_count"],
            status="ai-suggested",
            approval_state="pending",
            raw_script="\n".join(str(part.get("text", "")).strip() for part in scene_slice if str(part.get("text", "")).strip()),
            elements={"items": scene_data["elements"], "safety_flags": scene_data["safety_flags"], "characters": scene_data["characters"]},
        )
        db.add(scene_record)
        displayed.append(scene_record)

    db.commit()
    return {
        "version_id": version.id,
        "version_label": version.label,
        "scene_count": len(displayed),
        "scenes": [_breakdown_scene_summary(scene) for scene in displayed],
        "notice": "Breakdown is based on version {label}. If the script changes, you can re-sync.".format(label=version.label),
    }


@router.patch("/api/v1/projects/{project_id}/production/breakdown/{scene_id}")
def update_breakdown_scene(project_id: int, scene_id: int, body: BreakdownUpdate, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scene = db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.id == scene_id, ProductionBreakdownScene.project_id == project_id).first()
    if scene is None:
        raise HTTPException(status_code=404, detail="Breakdown scene not found.")
    if body.status is not None:
        scene.status = body.status
    if body.approval_state is not None:
        scene.approval_state = body.approval_state
    if body.description is not None:
        scene.description = body.description
    if body.elements is not None:
        scene.elements = body.elements
    db.commit()
    return _breakdown_scene_summary(scene)


@router.get("/api/v1/projects/{project_id}/production/element-lists")
def get_element_lists(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    scenes = db.query(ProductionBreakdownScene).filter(ProductionBreakdownScene.project_id == project_id).all()
    cast = []
    locations = []
    for scene in scenes:
        payload = scene.elements or {}
        for item in payload.get("items", []):
            entry = {
                "scene_id": scene.id,
                "scene_number": scene.scene_number,
                "name": item.get("name", ""),
                "category": item.get("category", "other"),
                "description": item.get("description", ""),
                "status": item.get("status", "suggested"),
            }
            if item.get("category") == "cast":
                cast.append(entry)
        if scene.location:
            locations.append({
                "scene_id": scene.id,
                "scene_number": scene.scene_number,
                "location": scene.location,
                "time_of_day": scene.time_of_day,
                "day_night": scene.day_night,
            })
    return {"cast": cast, "locations": locations}


@router.get("/api/v1/projects/{project_id}/production/activity")
def list_activity(project_id: int, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    items = db.query(ProductionActivityLog).filter(ProductionActivityLog.project_id == project_id).order_by(ProductionActivityLog.created_at.desc()).limit(50).all()
    return {
        "activity": [{
            "id": item.id,
            "actor_email": item.actor_email,
            "action": item.action,
            "details": item.details,
            "created_at": item.created_at.isoformat(),
        } for item in items],
    }


@router.post("/api/v1/projects/{project_id}/production/comments")
def create_comment(project_id: int, body: dict[str, Any], db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    comment = ProductionComment(
        project_id=project_id,
        scene_id=body.get("scene_id"),
        parent_id=body.get("parent_id"),
        author_email=user.email,
        text=str(body.get("text") or "").strip(),
        category=str(body.get("category") or "general"),
    )
    if not comment.text:
        raise HTTPException(status_code=422, detail="Comment text cannot be blank.")
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "scene_id": comment.scene_id,
        "parent_id": comment.parent_id,
        "author_email": comment.author_email,
        "text": comment.text,
        "category": comment.category,
    }
