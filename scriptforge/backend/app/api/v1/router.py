from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.ai.story_suggestions import (
    CharacterOptionsResponse,
    CharacterSuggestionRequest,
    StoryFieldSuggestionRequest,
    StoryOptionsResponse,
    suggest_character_profiles,
    suggest_story_field,
)
from app.database.connection import SessionLocal
from app.models.project import Character, ProductionChecklistItem, ProductionType, Project, Scene

router = APIRouter(prefix="/v1", tags=["v1"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbDep = Annotated[Session, Depends(get_db)]


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = None
    production_type: ProductionType = ProductionType.FEATURE_FILM
    genre: str = "Drama"
    subgenre: str | None = None
    expected_duration: str | None = None
    language: str = "English"
    setting: str | None = None
    historical_period: str | None = None
    target_audience: str | None = None
    status: str = "story-development"
    logline: str | None = None
    premise: str | None = None
    theme: str | None = None
    synopsis: str | None = None
    screenplay_outline: str | None = None
    screenplay_notes: str | None = None
    production_overview: str | None = None
    shot_list: str | None = None
    storyboard_notes: str | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    production_type: ProductionType | None = None
    genre: str | None = None
    subgenre: str | None = None
    expected_duration: str | None = None
    language: str | None = None
    setting: str | None = None
    historical_period: str | None = None
    target_audience: str | None = None
    status: str | None = None
    logline: str | None = None
    premise: str | None = None
    theme: str | None = None
    synopsis: str | None = None
    screenplay_outline: str | None = None
    screenplay_notes: str | None = None
    production_overview: str | None = None
    shot_list: str | None = None
    storyboard_notes: str | None = None


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    age: str | None = None
    role: str | None = None
    background: str | None = None
    goal: str | None = None
    internal_need: str | None = None
    fear: str | None = None
    weakness: str | None = None
    arc: str | None = None


class CharacterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    age: str | None = None
    role: str | None = None
    background: str | None = None
    goal: str | None = None
    internal_need: str | None = None
    fear: str | None = None
    weakness: str | None = None
    arc: str | None = None


class CharacterRead(BaseModel):
    id: int
    project_id: int
    name: str
    age: str | None = None
    role: str | None = None
    background: str | None = None
    goal: str | None = None
    internal_need: str | None = None
    fear: str | None = None
    weakness: str | None = None
    arc: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductionChecklistCreate(BaseModel):
    task: str = Field(..., min_length=1, max_length=200)


class ProductionChecklistUpdate(BaseModel):
    task: str | None = Field(default=None, min_length=1, max_length=200)
    completed: bool | None = None


class ProductionChecklistRead(BaseModel):
    id: int
    project_id: int
    task: str
    completed: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SceneCreate(BaseModel):
    heading: str = Field(..., min_length=1, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    time_of_day: str | None = Field(default=None, max_length=40)
    beat: str = Field(..., min_length=1, max_length=500)
    action: str | None = None
    characters: str | None = Field(default=None, max_length=500)


class SceneUpdate(BaseModel):
    heading: str | None = Field(default=None, min_length=1, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    time_of_day: str | None = Field(default=None, max_length=40)
    beat: str | None = Field(default=None, min_length=1, max_length=500)
    action: str | None = None
    characters: str | None = Field(default=None, max_length=500)


class SceneOrderUpdate(BaseModel):
    scene_ids: list[int] = Field(..., min_length=1)


class SceneRead(BaseModel):
    id: int
    project_id: int
    position: int
    heading: str
    location: str | None = None
    time_of_day: str | None = None
    beat: str
    action: str | None = None
    characters: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectRead(BaseModel):
    id: int
    title: str
    description: str | None
    production_type: ProductionType
    genre: str
    subgenre: str | None = None
    expected_duration: str | None = None
    language: str
    setting: str | None = None
    historical_period: str | None = None
    target_audience: str | None = None
    status: str
    logline: str | None = None
    premise: str | None = None
    theme: str | None = None
    synopsis: str | None = None
    screenplay_outline: str | None = None
    screenplay_notes: str | None = None
    production_overview: str | None = None
    shot_list: str | None = None
    storyboard_notes: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "scriptforge-api"}


@router.post("/ai/story-field-options", response_model=StoryOptionsResponse)
def get_story_field_options(request: StoryFieldSuggestionRequest):
    return suggest_story_field(request)


@router.post("/ai/character-options", response_model=CharacterOptionsResponse)
def get_character_options(request: CharacterSuggestionRequest):
    return suggest_character_profiles(request)


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(
    db: DbDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return db.query(Project).order_by(Project.created_at.desc()).offset(offset).limit(limit).all()


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(project: ProjectCreate, db: DbDep):
    db_project = Project(
        title=project.title,
        description=project.description,
        production_type=project.production_type,
        genre=project.genre,
        subgenre=project.subgenre,
        expected_duration=project.expected_duration,
        language=project.language,
        setting=project.setting,
        historical_period=project.historical_period,
        target_audience=project.target_audience,
        status=project.status,
        logline=project.logline,
        premise=project.premise,
        theme=project.theme,
        synopsis=project.synopsis,
        screenplay_outline=project.screenplay_outline,
        screenplay_notes=project.screenplay_notes,
        production_overview=project.production_overview,
        shot_list=project.shot_list,
        storyboard_notes=project.storyboard_notes,
    )
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, project_update: ProjectUpdate, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    for field, value in project_update.model_dump(exclude_unset=True).items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()


@router.get("/projects/{project_id}/story", response_model=ProjectRead)
def get_story(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/projects/{project_id}/story", response_model=ProjectRead)
def update_story(project_id: int, project_update: ProjectUpdate, db: DbDep):
    return update_project(project_id, project_update, db)


@router.get("/projects/{project_id}/characters", response_model=list[CharacterRead])
def list_characters(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return db.query(Character).filter(Character.project_id == project_id).order_by(Character.id.asc()).all()


@router.post("/projects/{project_id}/characters", response_model=CharacterRead, status_code=status.HTTP_201_CREATED)
def create_character(project_id: int, character: CharacterCreate, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    db_character = Character(project_id=project_id, **character.model_dump())
    db.add(db_character)
    db.commit()
    db.refresh(db_character)
    return db_character


@router.patch("/projects/{project_id}/characters/{character_id}", response_model=CharacterRead)
def update_character(
    project_id: int,
    character_id: int,
    character_update: CharacterUpdate,
    db: DbDep,
):
    character = (
        db.query(Character)
        .filter(Character.project_id == project_id, Character.id == character_id)
        .first()
    )
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")

    for field, value in character_update.model_dump(exclude_unset=True).items():
        setattr(character, field, value)

    db.commit()
    db.refresh(character)
    return character


@router.delete(
    "/projects/{project_id}/characters/{character_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_character(project_id: int, character_id: int, db: DbDep):
    character = (
        db.query(Character)
        .filter(Character.project_id == project_id, Character.id == character_id)
        .first()
    )
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    db.delete(character)
    db.commit()


@router.get(
    "/projects/{project_id}/production-checklist",
    response_model=list[ProductionChecklistRead],
)
def list_production_checklist(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return (
        db.query(ProductionChecklistItem)
        .filter(ProductionChecklistItem.project_id == project_id)
        .order_by(ProductionChecklistItem.id.asc())
        .all()
    )


@router.post(
    "/projects/{project_id}/production-checklist",
    response_model=ProductionChecklistRead,
    status_code=status.HTTP_201_CREATED,
)
def create_production_checklist_item(
    project_id: int,
    item: ProductionChecklistCreate,
    db: DbDep,
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    db_item = ProductionChecklistItem(project_id=project_id, task=item.task.strip())
    if not db_item.task:
        raise HTTPException(status_code=422, detail="Task cannot be blank")
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item


@router.patch(
    "/projects/{project_id}/production-checklist/{item_id}",
    response_model=ProductionChecklistRead,
)
def update_production_checklist_item(
    project_id: int,
    item_id: int,
    item_update: ProductionChecklistUpdate,
    db: DbDep,
):
    item = (
        db.query(ProductionChecklistItem)
        .filter(
            ProductionChecklistItem.project_id == project_id,
            ProductionChecklistItem.id == item_id,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found")

    updates = item_update.model_dump(exclude_unset=True)
    if "task" in updates:
        updates["task"] = updates["task"].strip()
        if not updates["task"]:
            raise HTTPException(status_code=422, detail="Task cannot be blank")
    for field, value in updates.items():
        setattr(item, field, value)

    db.commit()
    db.refresh(item)
    return item


@router.delete(
    "/projects/{project_id}/production-checklist/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_production_checklist_item(project_id: int, item_id: int, db: DbDep):
    item = (
        db.query(ProductionChecklistItem)
        .filter(
            ProductionChecklistItem.project_id == project_id,
            ProductionChecklistItem.id == item_id,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    db.delete(item)
    db.commit()


@router.get("/projects/{project_id}/scenes", response_model=list[SceneRead])
def list_scenes(project_id: int, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return (
        db.query(Scene)
        .filter(Scene.project_id == project_id)
        .order_by(Scene.position.asc(), Scene.id.asc())
        .all()
    )


@router.post(
    "/projects/{project_id}/scenes",
    response_model=SceneRead,
    status_code=status.HTTP_201_CREATED,
)
def create_scene(project_id: int, scene: SceneCreate, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    values = scene.model_dump()
    values["heading"] = values["heading"].strip()
    values["beat"] = values["beat"].strip()
    if not values["heading"] or not values["beat"]:
        raise HTTPException(status_code=422, detail="Scene heading and beat cannot be blank")
    position = (
        db.query(Scene.position)
        .filter(Scene.project_id == project_id)
        .order_by(Scene.position.desc())
        .limit(1)
        .scalar()
    )
    db_scene = Scene(project_id=project_id, position=(position + 1 if position is not None else 0), **values)
    db.add(db_scene)
    db.commit()
    db.refresh(db_scene)
    return db_scene


@router.patch("/projects/{project_id}/scenes/order", response_model=list[SceneRead])
def reorder_scenes(project_id: int, order_update: SceneOrderUpdate, db: DbDep):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    scenes = (
        db.query(Scene)
        .filter(Scene.project_id == project_id)
        .order_by(Scene.position.asc(), Scene.id.asc())
        .all()
    )
    requested_ids = order_update.scene_ids
    if len(requested_ids) != len(set(requested_ids)) or set(requested_ids) != {
        scene.id for scene in scenes
    }:
        raise HTTPException(status_code=422, detail="Scene order must include every project scene exactly once")

    scenes_by_id = {scene.id: scene for scene in scenes}
    for position, scene_id in enumerate(requested_ids):
        scenes_by_id[scene_id].position = position
    db.commit()
    return [scenes_by_id[scene_id] for scene_id in requested_ids]


@router.patch("/projects/{project_id}/scenes/{scene_id}", response_model=SceneRead)
def update_scene(project_id: int, scene_id: int, scene_update: SceneUpdate, db: DbDep):
    scene = (
        db.query(Scene)
        .filter(Scene.project_id == project_id, Scene.id == scene_id)
        .first()
    )
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")

    updates = scene_update.model_dump(exclude_unset=True)
    for field in ("heading", "beat"):
        if field in updates:
            updates[field] = updates[field].strip()
            if not updates[field]:
                raise HTTPException(status_code=422, detail=f"Scene {field} cannot be blank")
    for field, value in updates.items():
        setattr(scene, field, value)

    db.commit()
    db.refresh(scene)
    return scene


@router.delete(
    "/projects/{project_id}/scenes/{scene_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_scene(project_id: int, scene_id: int, db: DbDep):
    scene = (
        db.query(Scene)
        .filter(Scene.project_id == project_id, Scene.id == scene_id)
        .first()
    )
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    db.delete(scene)
    db.commit()
