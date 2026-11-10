from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.project import Project, ProductionType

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
    language: str = "English"
    target_audience: str | None = None
    status: str = "story-development"


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    production_type: ProductionType | None = None
    genre: str | None = None
    language: str | None = None
    target_audience: str | None = None
    status: str | None = None


class ProjectRead(BaseModel):
    id: int
    title: str
    description: str | None
    production_type: ProductionType
    genre: str
    language: str
    target_audience: str | None
    status: str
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
        language=project.language,
        target_audience=project.target_audience,
        status=project.status,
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
        if value is not None:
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
