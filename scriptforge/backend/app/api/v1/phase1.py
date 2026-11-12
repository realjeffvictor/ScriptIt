import json
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator
from sqlalchemy.orm import Session

from app.ai.project_assistant import stream_project_answer
from app.api.v1.auth import router as auth_router
from app.core.auth import CurrentUserDep, DbDep
from app.models.phase1 import (
    AISuggestion,
    ActivityLog,
    ProjectNote,
    StoryBibleVersion,
    StoryDevelopment,
    StoryDocumentVersion,
)
from app.models.project import Character, CharacterLink, ProductionType, Project
from app.models.structure import StructureWorkspace

router = APIRouter(prefix="/api/v1", tags=["phase-1"])
router.include_router(auth_router)
class ProjectCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    production_type: ProductionType
    genres: list[str] = Field(default_factory=list, max_length=10)
    genre: str | None = Field(default=None, max_length=500)
    subgenre: str | None = Field(default=None, max_length=160)
    expected_duration: str | None = Field(default=None, max_length=80)
    language: str = Field(default="English", max_length=100)
    target_audience: str | None = Field(default=None, max_length=160)
    production_scale: str | None = Field(default=None, max_length=40)
    country: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    community: str | None = Field(default=None, max_length=160)
    time_period: str | None = Field(default=None, max_length=120)
    setting: str | None = Field(default=None, max_length=500)
    historical_period: str | None = Field(default=None, max_length=120)
    number_of_seasons: int | None = Field(default=None, ge=1, le=100)
    episodes_per_season: int | None = Field(default=None, ge=1, le=100)
    status: str = Field(default="story-development", max_length=50)

    @model_validator(mode="after")
    def normalize_genres(self):
        genres = [value.strip() for value in self.genres if value.strip()]
        if not genres and self.genre:
            genres = [value.strip() for value in self.genre.split(",") if value.strip()]
        if not genres:
            raise ValueError("Choose at least one genre.")
        self.genres = list(dict.fromkeys(genres))
        self.genre = ", ".join(self.genres)
        self.title = self.title.strip()
        if not self.title:
            raise ValueError("Project title cannot be blank.")
        return self


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    production_type: ProductionType | None = None
    genres: list[str] | None = Field(default=None, max_length=10)
    genre: str | None = Field(default=None, max_length=500)
    subgenre: str | None = Field(default=None, max_length=160)
    expected_duration: str | None = Field(default=None, max_length=80)
    language: str | None = Field(default=None, max_length=100)
    target_audience: str | None = Field(default=None, max_length=160)
    production_scale: str | None = Field(default=None, max_length=40)
    country: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    community: str | None = Field(default=None, max_length=160)
    time_period: str | None = Field(default=None, max_length=120)
    setting: str | None = Field(default=None, max_length=500)
    historical_period: str | None = Field(default=None, max_length=120)
    number_of_seasons: int | None = Field(default=None, ge=1, le=100)
    episodes_per_season: int | None = Field(default=None, ge=1, le=100)
    archived: bool | None = None


class ProjectRead(BaseModel):
    id: int
    title: str
    description: str | None
    production_type: ProductionType
    genres: list[str]
    genre: str
    subgenre: str | None
    expected_duration: str | None
    language: str
    target_audience: str | None
    production_scale: str | None
    country: str | None
    region: str | None
    community: str | None
    time_period: str | None
    setting: str | None
    historical_period: str | None
    number_of_seasons: int | None
    episodes_per_season: int | None
    status: str
    archived: bool
    progress: int
    last_opened_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StoryUpdate(BaseModel):
    sections: dict[str, Any]


class StoryResponse(BaseModel):
    project_id: int
    sections: dict[str, Any]
    version: int
    updated_at: datetime
    approved_versions: list[dict[str, Any]]


class CharacterInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age: str | None = Field(default=None, max_length=30)
    role: str | None = Field(default=None, max_length=120)
    occupation: str | None = Field(default=None, max_length=160)
    personality: str | None = Field(default=None, max_length=5000)
    social_position: str | None = Field(default=None, max_length=160)
    background: str | None = Field(default=None, max_length=5000)
    goal: str | None = Field(default=None, max_length=3000)
    internal_need: str | None = Field(default=None, max_length=3000)
    fear: str | None = Field(default=None, max_length=3000)
    weakness: str | None = Field(default=None, max_length=3000)
    strengths: str | None = Field(default=None, max_length=3000)
    motivations: str | None = Field(default=None, max_length=3000)
    secrets: str | None = Field(default=None, max_length=3000)
    relationships: str | None = Field(default=None, max_length=5000)
    arc: str | None = Field(default=None, max_length=5000)
    conflict: str | None = Field(default=None, max_length=3000)
    character_function: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def trim_name(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Character name cannot be blank.")
        return self


class CharacterRead(CharacterInput):
    id: int
    project_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CharacterLinkInput(BaseModel):
    source_character_id: int = Field(ge=1)
    target_character_id: int = Field(ge=1)
    relationship: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def validate_link(self):
        self.relationship = self.relationship.strip()
        if self.source_character_id == self.target_character_id:
            raise ValueError("A character cannot be linked to itself.")
        if not self.relationship:
            raise ValueError("Describe the relationship.")
        return self


class CharacterLinkRead(CharacterLinkInput):
    id: int
    project_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NoteInput(BaseModel):
    note: str = Field(min_length=1, max_length=3000)

    @model_validator(mode="after")
    def trim_note(self):
        self.note = self.note.strip()
        if not self.note:
            raise ValueError("Correction cannot be blank.")
        return self


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    mode: Literal[
        "Story Consultant",
        "Character Development Specialist",
        "Historical and Cultural Research Assistant",
        "Continuity Checker",
        "General Chat",
        "Story Structure Consultant",
        "Screenplay Writer",
        "Script Doctor",
        "Dialogue Specialist",
    ] = "Story Consultant"
    target_field: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def trim_message(self):
        self.message = self.message.strip()
        if not self.message:
            raise ValueError("Message cannot be blank.")
        return self


class SuggestionUpdate(BaseModel):
    action: Literal["accepted", "edited", "dismissed"]
    text: str | None = Field(default=None, max_length=12000)
    target_field: str | None = Field(default=None, max_length=100)


def _project_data(project: Project) -> dict[str, Any]:
    data = ProjectRead.model_validate(project).model_dump(mode="json")
    if not data["genres"]:
        data["genres"] = [part.strip() for part in project.genre.split(",") if part.strip()]
    return data


def owned_project(db: Session, project_id: int, owner_id: int) -> Project:
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == owner_id)
        .first()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def record_activity(db: Session, project: Project, user_id: int, action: str, details=None):
    db.add(
        ActivityLog(
            project_id=project.id,
            user_id=user_id,
            action=action,
            details=details or {},
        )
    )


def _default_sections(project: Project) -> dict[str, Any]:
    common = {
        "logline": project.logline or "",
        "story_about": "",
        "premise": project.premise or "",
        "theme_question": "",
        "deeper_meaning": project.theme or "",
        "audience_response": "",
        "setting": {
            "country": project.country or "",
            "region": project.region or "",
            "community": project.community or "",
            "period": project.time_period or project.historical_period or "",
            "culture": "",
            "language": project.language or "",
            "religion_beliefs": "",
            "social_structures": "",
            "political_environment": "",
            "economic_conditions": "",
            "traditional_practices": "",
            "technology": "",
        },
        "unresolved_questions": [],
        "assessment": "",
    }
    if project.production_type == ProductionType.TELEVISION_SERIES:
        common["series"] = {
            "title": project.title,
            "logline": project.logline or "",
            "premise": project.premise or "",
            "theme": project.theme or "",
            "synopsis": project.synopsis or "",
            "main_characters": "",
            "central_conflict": "",
            "number_of_seasons": project.number_of_seasons or 1,
            "episodes_per_season": project.episodes_per_season or "",
            "episode_duration": project.expected_duration or "45 minutes",
        }
    elif project.production_type == ProductionType.DOCUMENTARY:
        common["documentary"] = {
            "subject": "",
            "central_question": "",
            "thesis": "",
            "research_direction": "",
            "interview_subjects": [],
            "evidence_sources": [],
            "archival_materials": [],
        }
    else:
        common["synopsis"] = project.synopsis or ""
    return common


def store_story_version(db: Session, project: Project, story: StoryDevelopment) -> None:
    characters = (
        db.query(Character)
        .filter(Character.project_id == project.id)
        .order_by(Character.id.asc())
        .all()
    )
    links = (
        db.query(CharacterLink)
        .filter(CharacterLink.project_id == project.id)
        .order_by(CharacterLink.id.asc())
        .all()
    )
    version = (
        db.query(StoryDocumentVersion)
        .filter(
            StoryDocumentVersion.project_id == project.id,
            StoryDocumentVersion.version == story.version,
        )
        .first()
    )
    values = {
        "sections": story.sections,
        "characters": [CharacterRead.model_validate(item).model_dump(mode="json") for item in characters],
        "character_links": [
            {
                "source_character_id": item.source_character_id,
                "target_character_id": item.target_character_id,
                "relationship": item.relationship,
            }
            for item in links
        ],
    }
    if version is None:
        db.add(StoryDocumentVersion(project_id=project.id, version=story.version, **values))
    else:
        for field, value in values.items():
            setattr(version, field, value)


def get_story_document(db: Session, project: Project) -> StoryDevelopment:
    story = db.query(StoryDevelopment).filter(StoryDevelopment.project_id == project.id).first()
    if story is None:
        story = StoryDevelopment(project_id=project.id, sections=_default_sections(project), version=1)
        db.add(story)
        db.flush()
        store_story_version(db, project, story)
        db.flush()
    return story


def story_response(db: Session, project: Project) -> StoryResponse:
    story = get_story_document(db, project)
    versions = (
        db.query(StoryBibleVersion)
        .filter(StoryBibleVersion.project_id == project.id)
        .order_by(StoryBibleVersion.version.desc())
        .all()
    )
    return StoryResponse(
        project_id=project.id,
        sections=story.sections,
        version=story.version,
        updated_at=story.updated_at,
        approved_versions=[
            {"id": item.id, "version": item.version, "snapshot": item.snapshot, "created_at": item.created_at}
            for item in versions
        ],
    )


def project_progress(db: Session, project: Project) -> int:
    story = db.query(StoryDevelopment).filter(StoryDevelopment.project_id == project.id).first()
    sections = story.sections if story else _default_sections(project)
    required = ["logline", "premise", "theme_question"]
    if project.production_type == ProductionType.TELEVISION_SERIES:
        required += ["series"]
    elif project.production_type == ProductionType.DOCUMENTARY:
        required += ["documentary"]
    else:
        required += ["synopsis"]
    required += ["setting"]
    def section_complete(key: str) -> bool:
        value = sections.get(key)
        if key == "setting" and isinstance(value, dict):
            return any(
                isinstance(item, str) and item.strip()
                for field, item in value.items()
                if field != "language"
            )
        if key == "series" and isinstance(value, dict):
            return any(
                isinstance(value.get(field), str) and value[field].strip()
                for field in ("logline", "premise", "synopsis", "central_conflict")
            )
        if key == "documentary" and isinstance(value, dict):
            return any(
                isinstance(value.get(field), str) and value[field].strip()
                for field in ("subject", "central_question", "thesis", "research_direction")
            )
        return bool(value) and (not isinstance(value, str) or bool(value.strip()))

    completed = sum(section_complete(key) for key in required)
    if db.query(StoryBibleVersion.id).filter(StoryBibleVersion.project_id == project.id).first():
        completed += 1
        required.append("approval")
    return round(completed / (len(required) + (0 if "approval" in required else 1)) * 100)


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "scriptforge-api"}


@router.get("/ai/status")
def ai_status():
    from app.ai.provider import missing_configuration_variable

    missing_variable = missing_configuration_variable()
    return {"configured": missing_variable is None, "missing_variable": missing_variable}


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(
    db: DbDep,
    user: CurrentUserDep,
    include_archived: bool = False,
    limit: int = Query(default=200, ge=1, le=200),
):
    query = db.query(Project).filter(Project.owner_id == user.id)
    if not include_archived:
        query = query.filter(Project.archived.is_(False))
    projects = query.order_by(Project.last_opened_at.desc().nullslast(), Project.updated_at.desc()).limit(limit).all()
    return [_project_data(project) | {"progress": project_progress(db, project)} for project in projects]


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: DbDep, user: CurrentUserDep):
    values = body.model_dump()
    values["genre"] = ", ".join(body.genres)
    values["owner_id"] = user.id
    project = Project(**values)
    db.add(project)
    db.flush()
    get_story_document(db, project)
    record_activity(db, project, user.id, "project-created")
    db.commit()
    db.refresh(project)
    return _project_data(project)


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    project.last_opened_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(project)
    return _project_data(project) | {"progress": project_progress(db, project)}


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, body: ProjectUpdate, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    updates = body.model_dump(exclude_unset=True)
    if "genres" in updates and updates["genres"] is not None:
        updates["genres"] = list(dict.fromkeys(item.strip() for item in updates["genres"] if item.strip()))
        if not updates["genres"]:
            raise HTTPException(status_code=422, detail="Choose at least one genre.")
        updates["genre"] = ", ".join(updates["genres"])
    elif "genre" in updates and updates["genre"] is not None:
        updates["genres"] = [item.strip() for item in updates["genre"].split(",") if item.strip()]
    if "title" in updates:
        updates["title"] = updates["title"].strip()
        if not updates["title"]:
            raise HTTPException(status_code=422, detail="Project title cannot be blank.")
    for field, value in updates.items():
        setattr(project, field, value)
    record_activity(db, project, user.id, "project-updated", {"fields": list(updates)})
    db.commit()
    db.refresh(project)
    return _project_data(project)


@router.post("/projects/{project_id}/duplicate", response_model=ProjectRead, status_code=201)
def duplicate_project(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    values = {
        key: getattr(project, key)
        for key in (
            "description", "production_type", "genres", "genre", "subgenre", "expected_duration",
            "language", "target_audience", "production_scale", "country", "region", "community",
            "time_period", "setting", "historical_period", "number_of_seasons", "episodes_per_season",
            "status", "logline", "premise", "theme", "synopsis",
        )
    }
    duplicate = Project(owner_id=user.id, title=f"{project.title} (Copy)", **values)
    db.add(duplicate)
    db.flush()
    original_story = db.query(StoryDevelopment).filter(StoryDevelopment.project_id == project.id).first()
    if original_story:
        duplicate_story = StoryDevelopment(
            project_id=duplicate.id,
            sections=original_story.sections,
            version=1,
        )
        db.add(duplicate_story)
        db.flush()
        db.add(StoryDocumentVersion(project_id=duplicate.id, version=1, sections=original_story.sections))
    character_ids: dict[int, int] = {}
    source_characters = db.query(Character).filter(Character.project_id == project.id).all()
    for character in source_characters:
        copied_character = Character(
                project_id=duplicate.id,
                **{
                    key: getattr(character, key)
                    for key in (
                        "name", "age", "role", "occupation", "personality", "social_position", "background",
                        "goal", "internal_need", "fear", "weakness", "strengths", "motivations", "secrets",
                        "relationships", "arc", "conflict", "character_function",
                    )
                },
            )
        db.add(copied_character)
        db.flush()
        character_ids[character.id] = copied_character.id
    for link in db.query(CharacterLink).filter(CharacterLink.project_id == project.id).all():
        db.add(
            CharacterLink(
                project_id=duplicate.id,
                source_character_id=character_ids[link.source_character_id],
                target_character_id=character_ids[link.target_character_id],
                relationship=link.relationship,
            )
        )
    duplicate_story = db.query(StoryDevelopment).filter(StoryDevelopment.project_id == duplicate.id).first()
    if duplicate_story is not None:
        store_story_version(db, duplicate, duplicate_story)
    record_activity(db, duplicate, user.id, "project-duplicated", {"source_project_id": project.id})
    db.commit()
    db.refresh(duplicate)
    return _project_data(duplicate)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    for model in (
        CharacterLink,
        Character,
        StoryDevelopment,
        StoryDocumentVersion,
        StoryBibleVersion,
        AISuggestion,
        ProjectNote,
        ActivityLog,
    ):
        db.query(model).filter(model.project_id == project.id).delete(synchronize_session=False)
    db.delete(project)
    db.commit()


@router.get("/projects/{project_id}/story", response_model=StoryResponse)
def get_story(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    result = story_response(db, project)
    db.commit()
    return result


@router.patch("/projects/{project_id}/story", response_model=StoryResponse)
def update_story(project_id: int, body: StoryUpdate, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    if len(json.dumps(body.sections, ensure_ascii=False)) > 500_000:
        raise HTTPException(status_code=413, detail="Story document is too large.")
    story = get_story_document(db, project)
    if story.sections == body.sections:
        return story_response(db, project)
    story.version += 1
    story.sections = body.sections
    project.logline = str(body.sections.get("logline") or "") or None
    project.premise = str(body.sections.get("premise") or "") or None
    project.theme = str(body.sections.get("deeper_meaning") or body.sections.get("theme") or "") or None
    project.synopsis = str(
        body.sections.get("synopsis")
        or (body.sections.get("series") or {}).get("synopsis")
        or ""
    ) or None
    setting = body.sections.get("setting") or {}
    if isinstance(setting, dict):
        project.country = setting.get("country") or None
        project.region = setting.get("region") or None
        project.community = setting.get("community") or None
        project.time_period = setting.get("period") or None
    series = body.sections.get("series")
    if isinstance(series, dict):
        project.number_of_seasons = series.get("number_of_seasons") or None
        project.episodes_per_season = series.get("episodes_per_season") or None
        project.expected_duration = series.get("episode_duration") or project.expected_duration
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "story-updated", {"version": story.version})
    db.commit()
    return story_response(db, project)


@router.get("/projects/{project_id}/story/versions")
def list_story_versions(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    versions = (
        db.query(StoryDocumentVersion)
        .filter(StoryDocumentVersion.project_id == project.id)
        .order_by(StoryDocumentVersion.version.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "version": item.version,
            "sections": item.sections,
            "characters": item.characters,
            "character_links": item.character_links,
            "created_at": item.created_at,
        }
        for item in versions
    ]


@router.post("/projects/{project_id}/story/approve")
def approve_story(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    story = get_story_document(db, project)
    latest = (
        db.query(StoryBibleVersion)
        .filter(StoryBibleVersion.project_id == project.id)
        .order_by(StoryBibleVersion.version.desc())
        .first()
    )
    version = latest.version + 1 if latest else 1
    characters = (
        db.query(Character)
        .filter(Character.project_id == project.id)
        .order_by(Character.id.asc())
        .all()
    )
    snapshot = {
        "project": _project_data(project),
        "sections": story.sections,
        "characters": [CharacterRead.model_validate(item).model_dump(mode="json") for item in characters],
        "character_links": [
            {"source_character_id": item.source_character_id, "target_character_id": item.target_character_id, "relationship": item.relationship}
            for item in db.query(CharacterLink).filter(CharacterLink.project_id == project.id).all()
        ],
    }
    bible = StoryBibleVersion(project_id=project.id, version=version, snapshot=snapshot)
    db.add(bible)
    record_activity(db, project, user.id, "story-approved", {"version": version})
    db.commit()
    db.refresh(bible)
    return {"id": bible.id, "version": bible.version, "snapshot": bible.snapshot, "created_at": bible.created_at}


@router.get("/projects/{project_id}/characters", response_model=list[CharacterRead])
def list_characters(project_id: int, db: DbDep, user: CurrentUserDep):
    owned_project(db, project_id, user.id)
    return (
        db.query(Character)
        .filter(Character.project_id == project_id)
        .order_by(Character.id.asc())
        .all()
    )


@router.post("/projects/{project_id}/characters", response_model=CharacterRead, status_code=201)
def create_character(project_id: int, body: CharacterInput, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    if project.production_type == ProductionType.DOCUMENTARY:
        raise HTTPException(status_code=422, detail="Documentary projects use interview subjects, not fictional characters.")
    character = Character(project_id=project.id, **body.model_dump())
    db.add(character)
    db.flush()
    story = get_story_document(db, project)
    story.version += 1
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "character-created", {"name": character.name})
    db.commit()
    db.refresh(character)
    return character


@router.patch("/projects/{project_id}/characters/{character_id}", response_model=CharacterRead)
def update_character(
    project_id: int,
    character_id: int,
    body: CharacterInput,
    db: DbDep,
    user: CurrentUserDep,
):
    project = owned_project(db, project_id, user.id)
    character = (
        db.query(Character)
        .filter(Character.id == character_id, Character.project_id == project.id)
        .first()
    )
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    for key, value in body.model_dump().items():
        setattr(character, key, value)
    story = get_story_document(db, project)
    story.version += 1
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "character-updated", {"character_id": character.id})
    db.commit()
    db.refresh(character)
    return character


@router.delete("/projects/{project_id}/characters/{character_id}", status_code=204)
def delete_character(project_id: int, character_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    character = (
        db.query(Character)
        .filter(Character.id == character_id, Character.project_id == project.id)
        .first()
    )
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    db.query(CharacterLink).filter(
        CharacterLink.project_id == project.id,
        (CharacterLink.source_character_id == character_id)
        | (CharacterLink.target_character_id == character_id),
    ).delete(synchronize_session=False)
    db.delete(character)
    db.flush()
    story = get_story_document(db, project)
    story.version += 1
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "character-deleted", {"character_id": character_id})
    db.commit()


@router.get("/projects/{project_id}/character-links", response_model=list[CharacterLinkRead])
def list_character_links(project_id: int, db: DbDep, user: CurrentUserDep):
    owned_project(db, project_id, user.id)
    return (
        db.query(CharacterLink)
        .filter(CharacterLink.project_id == project_id)
        .order_by(CharacterLink.id.asc())
        .all()
    )


@router.post("/projects/{project_id}/character-links", response_model=CharacterLinkRead, status_code=201)
def create_character_link(project_id: int, body: CharacterLinkInput, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    character_ids = {body.source_character_id, body.target_character_id}
    found = {
        row[0]
        for row in db.query(Character.id)
        .filter(Character.project_id == project.id, Character.id.in_(character_ids))
        .all()
    }
    if found != character_ids:
        raise HTTPException(status_code=404, detail="One or both characters were not found in this project.")
    existing = (
        db.query(CharacterLink)
        .filter(
            CharacterLink.project_id == project.id,
            CharacterLink.source_character_id == body.source_character_id,
            CharacterLink.target_character_id == body.target_character_id,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="These characters are already linked.")
    link = CharacterLink(project_id=project.id, **body.model_dump())
    db.add(link)
    db.flush()
    story = get_story_document(db, project)
    story.version += 1
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "character-linked", {"link": body.model_dump()})
    db.commit()
    db.refresh(link)
    return link


@router.delete("/projects/{project_id}/character-links/{link_id}", status_code=204)
def delete_character_link(project_id: int, link_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    link = (
        db.query(CharacterLink)
        .filter(CharacterLink.id == link_id, CharacterLink.project_id == project.id)
        .first()
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Character link not found.")
    db.delete(link)
    db.flush()
    story = get_story_document(db, project)
    story.version += 1
    store_story_version(db, project, story)
    record_activity(db, project, user.id, "character-link-removed", {"link_id": link_id})
    db.commit()


@router.post("/projects/{project_id}/notes", status_code=201)
def add_project_note(project_id: int, body: NoteInput, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    note = ProjectNote(project_id=project.id, note=body.note)
    db.add(note)
    record_activity(db, project, user.id, "ai-context-correction-added")
    db.commit()
    db.refresh(note)
    return {"id": note.id, "note": note.note, "created_at": note.created_at}


@router.get("/projects/{project_id}/notes")
def list_project_notes(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    notes = (
        db.query(ProjectNote)
        .filter(ProjectNote.project_id == project.id)
        .order_by(ProjectNote.created_at.desc())
        .limit(100)
        .all()
    )
    return [{"id": item.id, "note": item.note, "created_at": item.created_at} for item in notes]


@router.post("/projects/{project_id}/ai/chat")
def project_ai_chat(project_id: int, body: AssistantRequest, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    story = get_story_document(db, project)
    characters = (
        db.query(Character)
        .filter(Character.project_id == project.id)
        .order_by(Character.id.asc())
        .all()
    )
    character_links = (
        db.query(CharacterLink)
        .filter(CharacterLink.project_id == project.id)
        .order_by(CharacterLink.id.asc())
        .all()
    )
    notes = (
        db.query(ProjectNote)
        .filter(ProjectNote.project_id == project.id)
        .order_by(ProjectNote.created_at.asc())
        .limit(100)
        .all()
    )
    approved = (
        db.query(StoryBibleVersion)
        .filter(StoryBibleVersion.project_id == project.id)
        .order_by(StoryBibleVersion.version.desc())
        .first()
    )
    structure = (
        db.query(StructureWorkspace)
        .filter(StructureWorkspace.project_id == project.id)
        .first()
    )
    context = {
        "project": _project_data(project),
        "story_development": story.sections,
        "characters": [CharacterRead.model_validate(item).model_dump(mode="json") for item in characters],
        "character_links": [
            {"source_character_id": item.source_character_id, "target_character_id": item.target_character_id, "relationship": item.relationship}
            for item in character_links
        ],
        "latest_approved_story_bible": approved.snapshot if approved else None,
        "approved_structure": (
            {
                "beat_sheet": structure.beats if structure.beat_status == "approved" else None,
                "treatment": structure.treatment if structure.treatment_status == "approved" else None,
                "outline": structure.scenes if structure.outline_status == "approved" else None,
                "seasons": (
                    [item for item in structure.seasons if item.get("status") == "approved"]
                    if project.production_type.value == "television-series" else None
                ),
                "episodes": (
                    [item for item in structure.episodes if item.get("status") == "structure-complete"]
                    if project.production_type.value == "television-series" else None
                ),
                "documentary_items": structure.documentary_items if project.production_type.value == "documentary" else None,
            }
            if structure else None
        ),
        "writer_corrections": [item.note for item in notes],
        "request": body.message,
    }
    db.commit()

    def events():
        response_text = ""
        try:
            for chunk in stream_project_answer(body.mode, context):
                response_text += chunk
                yield f"data: {json.dumps({'token': chunk}, ensure_ascii=False)}\n\n"
        except HTTPException as exc:
            yield f"event: error\ndata: {json.dumps({'message': exc.detail})}\n\n"
            return
        if not response_text.strip():
            yield "event: error\ndata: {\"message\":\"The AI provider returned an empty response. Please retry.\"}\n\n"
            return
        suggestion = AISuggestion(
            project_id=project_id,
            mode=body.mode,
            prompt=body.message,
            response=response_text,
            target_field=body.target_field,
            status="pending",
        )
        db.add(suggestion)
        db.commit()
        db.refresh(suggestion)
        yield f"event: done\ndata: {json.dumps({'suggestion_id': suggestion.id})}\n\n"

    from fastapi.responses import StreamingResponse

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.patch("/projects/{project_id}/ai/suggestions/{suggestion_id}")
def update_suggestion(
    project_id: int,
    suggestion_id: int,
    body: SuggestionUpdate,
    db: DbDep,
    user: CurrentUserDep,
):
    project = owned_project(db, project_id, user.id)
    suggestion = (
        db.query(AISuggestion)
        .filter(AISuggestion.id == suggestion_id, AISuggestion.project_id == project.id)
        .first()
    )
    if suggestion is None:
        raise HTTPException(status_code=404, detail="Suggestion not found.")
    if suggestion.status != "pending":
        raise HTTPException(status_code=409, detail="This suggestion has already been resolved.")
    updated_story = None
    if body.action in ("accepted", "edited"):
        text = (body.text if body.text is not None else suggestion.response) or ""
        if not text.strip():
            raise HTTPException(status_code=422, detail="Suggestion cannot be blank.")
        target_field = body.target_field or suggestion.target_field
        if target_field:
            story = get_story_document(db, project)
            sections = dict(story.sections)
            path = target_field.split(".")
            value: Any = sections
            for key in path[:-1]:
                value = value.get(key) if isinstance(value, dict) else None
                if value is None:
                    break
            if not isinstance(value, dict) or path[-1] not in value:
                raise HTTPException(status_code=422, detail="Target story field does not exist.")
            current_value = value[path[-1]]
            if isinstance(current_value, dict) and "text" in current_value:
                current_value["text"] = text
            else:
                value[path[-1]] = text
            story.sections = sections
            story.version += 1
            store_story_version(db, project, story)
            if target_field == "logline":
                project.logline = text
            elif target_field == "premise":
                project.premise = text
            elif target_field in ("deeper_meaning", "theme"):
                project.theme = text
            elif target_field in ("synopsis", "series.synopsis"):
                project.synopsis = text
            updated_story = {"sections": sections, "version": story.version}
        suggestion.response = text
        suggestion.target_field = target_field
    suggestion.status = body.action
    record_activity(db, project, user.id, f"ai-suggestion-{body.action}", {"suggestion_id": suggestion.id})
    db.commit()
    return {
        "id": suggestion.id,
        "status": suggestion.status,
        "target_field": suggestion.target_field,
        "story": updated_story,
    }


@router.get("/projects/{project_id}/ai/suggestions")
def list_suggestions(project_id: int, db: DbDep, user: CurrentUserDep):
    project = owned_project(db, project_id, user.id)
    items = (
        db.query(AISuggestion)
        .filter(AISuggestion.project_id == project.id)
        .order_by(AISuggestion.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": item.id,
            "mode": item.mode,
            "prompt": item.prompt,
            "response": item.response,
            "status": item.status,
            "target_field": item.target_field,
            "created_at": item.created_at,
        }
        for item in items
    ]
