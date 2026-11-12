import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from app.core.auth import CurrentUserDep, DbDep
from app.models.project import Project, ProductionType
from app.models.screenplay import Screenplay, ScreenplayVersion

router = APIRouter(prefix="/api/v1/projects/{project_id}/screenplay", tags=["screenplay"])

ElementType = Literal[
    "scene_heading", "action", "character", "dialogue", "parenthetical",
    "transition", "shot", "centered_text", "page_break",
]
TRANSITIONS = {"CUT TO:", "FADE IN:", "FADE OUT.", "DISSOLVE TO:", "SMASH CUT TO:"}
SCENE_PREFIX = re.compile(r"^(INT\.?/EXT\.?|INT\.|EXT\.)\s+", re.IGNORECASE)


class ScreenplayElement(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    type: ElementType
    text: str = Field(default="", max_length=20000)

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str, info):
        if info.data.get("type") == "scene_heading" or info.data.get("type") in {
            "character", "transition"
        }:
            return value.upper()
        if info.data.get("type") == "parenthetical":
            value = value.strip().strip("()").lower()
            return f"({value})" if value else ""
        return value


class ScreenplayUpdate(BaseModel):
    elements: list[ScreenplayElement] = Field(max_length=10000)
    title_page: dict[str, str] = Field(default_factory=dict)
    settings: dict[str, Any] = Field(default_factory=dict)
    source: Literal["autosave", "manual", "import"] = "autosave"
    label: str | None = Field(default=None, max_length=200)
    snapshot: bool = False


class ImportPreviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2_000_000)


def _owned_project(db: DbDep, project_id: int, user: CurrentUserDep) -> Project:
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.owner_id == user.id,
    ).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    if project.production_type not in {
        ProductionType.FEATURE_FILM,
        ProductionType.SHORT_FILM,
        ProductionType.TELEVISION_SERIES,
        ProductionType.DOCUMENTARY,
    }:
        raise HTTPException(status_code=422, detail="Screenplay editing is not available for this project.")
    return project


def _empty_screenplay(project: Project) -> Screenplay:
    return Screenplay(
        project_id=project.id,
        elements=[{"id": str(uuid.uuid4()), "type": "scene_heading", "text": "INT. "},
                  {"id": str(uuid.uuid4()), "type": "action", "text": ""}],
        title_page={"title": project.title, "draft_date": datetime.now(timezone.utc).date().isoformat()},
        settings={"include_title_page": True, "watermark": "", "show_contd": True},
    )


def _screenplay(db: DbDep, project: Project) -> Screenplay:
    screenplay = db.query(Screenplay).filter(Screenplay.project_id == project.id).first()
    if screenplay is None:
        screenplay = _empty_screenplay(project)
        db.add(screenplay)
        db.flush()
    return screenplay


def _version(
    db: DbDep,
    screenplay: Screenplay,
    user_id: int,
    source: str,
    label: str,
) -> ScreenplayVersion:
    version = ScreenplayVersion(
        screenplay_id=screenplay.id,
        elements=screenplay.elements,
        title_page=screenplay.title_page,
        settings=screenplay.settings,
        source=source,
        label=label,
        author_id=user_id,
    )
    db.add(version)
    db.flush()
    return version


def _version_data(version: ScreenplayVersion) -> dict[str, Any]:
    return {
        "id": version.id,
        "label": version.label,
        "source": version.source,
        "author_id": version.author_id,
        "created_at": version.created_at,
        "elements": version.elements,
        "title_page": version.title_page,
        "settings": version.settings,
    }


@router.get("")
def get_screenplay(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = _screenplay(db, project)
    db.commit()
    return {
        "id": screenplay.id,
        "project_id": project.id,
        "project_title": project.title,
        "production_type": project.production_type.value,
        "expected_duration": project.expected_duration,
        "elements": screenplay.elements,
        "title_page": screenplay.title_page,
        "settings": screenplay.settings,
        "updated_at": screenplay.updated_at,
    }


@router.put("")
def update_screenplay(project_id: int, body: ScreenplayUpdate, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = _screenplay(db, project)
    if body.source == "import":
        _version(
            db, screenplay, user.id, body.source,
            body.label or "Imported screenplay",
        )
    screenplay.elements = [element.model_dump() for element in body.elements]
    screenplay.title_page = body.title_page
    screenplay.settings = body.settings
    if body.source == "manual" or body.snapshot:
        _version(
            db, screenplay, user.id, body.source,
            body.label or ("Automatic snapshot" if body.source == "autosave" else "Manual save"),
        )
    db.commit()
    db.refresh(screenplay)
    return {"updated_at": screenplay.updated_at, "element_count": len(screenplay.elements)}


@router.get("/versions")
def list_versions(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = _screenplay(db, project)
    db.commit()
    versions = (
        db.query(ScreenplayVersion)
        .filter(ScreenplayVersion.screenplay_id == screenplay.id)
        .order_by(ScreenplayVersion.created_at.desc(), ScreenplayVersion.id.desc())
        .limit(100)
        .all()
    )
    return [_version_data(version) for version in versions]


@router.post("/versions/{version_id}/restore")
def restore_version(project_id: int, version_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = _screenplay(db, project)
    version = db.query(ScreenplayVersion).filter(
        ScreenplayVersion.id == version_id,
        ScreenplayVersion.screenplay_id == screenplay.id,
    ).first()
    if version is None:
        raise HTTPException(status_code=404, detail="Screenplay version not found.")
    _version(db, screenplay, user.id, "manual", f"Before restoring: {version.label}")
    screenplay.elements = version.elements
    screenplay.title_page = version.title_page
    screenplay.settings = version.settings
    db.commit()
    return {"restored_version_id": version.id}


@router.post("/import/preview")
def preview_import(project_id: int, body: ImportPreviewRequest, db: DbDep, user: CurrentUserDep):
    _owned_project(db, project_id, user)
    elements = parse_script_text(body.text)
    return {"elements": elements, "element_count": len(elements)}


@router.get("/export/fountain")
def export_fountain(project_id: int, db: DbDep, user: CurrentUserDep):
    project = _owned_project(db, project_id, user)
    screenplay = _screenplay(db, project)
    db.commit()
    text = elements_to_fountain(screenplay.elements, screenplay.title_page)
    return Response(
        content=text,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_safe_filename(project.title)}.fountain"'},
    )


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-") or "screenplay"


def parse_script_text(text: str) -> list[dict[str, str]]:
    elements: list[dict[str, str]] = []
    previous_type = "action"
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        upper = line.upper()
        if line == "===":
            kind = "scene_heading"
        elif SCENE_PREFIX.match(upper):
            kind, line = "scene_heading", upper
        elif upper in TRANSITIONS:
            kind, line = "transition", upper
        elif line.startswith("(") and line.endswith(")"):
            kind = "parenthetical"
            line = f"({line[1:-1].lower()})"
        elif line.startswith(".") and line.endswith("."):
            kind, line = "centered_text", line.strip(".")
        elif re.fullmatch(r"[A-Z][A-Z0-9 .()'\-]{0,40}", line) and not line.endswith(":"):
            kind, line = "character", upper
        elif previous_type in {"character", "parenthetical", "dialogue"}:
            kind = "dialogue"
        else:
            kind = "action"
        elements.append({"id": str(uuid.uuid4()), "type": kind, "text": line})
        previous_type = kind
    return elements


def elements_to_fountain(elements: list[dict[str, str]], title_page: dict[str, str]) -> str:
    lines: list[str] = []
    for key in ("title", "credit", "author", "draft_date", "contact"):
        value = title_page.get(key)
        if value:
            lines.extend([f"{key}: {value}", ""])
    if lines:
        lines.append("")
    for item in elements:
        kind, text = item["type"], item.get("text", "")
        if kind == "scene_heading":
            lines.extend(["", text.upper(), ""])
        elif kind == "character":
            lines.extend(["", text.upper()])
        elif kind == "dialogue":
            lines.extend([text, ""])
        elif kind == "parenthetical":
            lines.append(text if text.startswith("(") else f"({text})")
        elif kind == "transition":
            lines.extend(["", f"> {text.upper()}", ""])
        elif kind == "centered_text":
            lines.extend([f">{text}<", ""])
        elif kind == "page_break":
            lines.extend(["===", ""])
        elif kind == "shot":
            lines.extend(["", f"!{text}", ""])
        elif text:
            lines.extend([text, ""])
    return "\n".join(lines).rstrip() + "\n"
