from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.project import Character, ProductionType, Project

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
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "scriptforge-api"}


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
