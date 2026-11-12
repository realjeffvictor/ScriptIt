from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.phase1 import router as api_router
from app.api.v1.rewrites import router as rewrites_router
from app.api.v1.screenplay import router as screenplay_router
from app.api.v1.structure import router as structure_router
from app.core.config import settings
from app.database.base import Base
from app.database.connection import engine, migrate_existing_schema
from app.models.phase1 import (
    AISuggestion,
    ActivityLog,
    PasswordResetToken,
    ProjectNote,
    StoryBibleVersion,
    StoryDevelopment,
    StoryDocumentVersion,
    User,
)
from app.models.project import Character, Project, ProductionChecklistItem, Scene
from app.models.screenplay import RewriteReport, RewriteTask, Screenplay, ScreenplayVersion
from app.models.structure import StructureVersion, StructureWorkspace

Base.metadata.create_all(bind=engine)
migrate_existing_schema()

app = FastAPI(
    title="ScriptForge",
    version="0.1.0",
    description="AI-powered scriptwriting and film production platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

app.include_router(api_router)
app.include_router(screenplay_router)
app.include_router(structure_router)
app.include_router(rewrites_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Welcome to ScriptForge"}
