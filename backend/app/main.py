from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.feedback import router as feedback_router
from app.api.v1.packaging import router as packaging_router
from app.api.v1.phase1 import router as api_router
from app.api.v1.production_package import router as production_package_router
from app.api.v1.planning import router as planning_router
from app.api.v1.preproduction import router as preproduction_router
from app.api.v1.rewrites import router as rewrites_router
from app.api.v1.screenplay import router as screenplay_router
from app.api.v1.shooting_script import router as shooting_script_router
from app.api.v1.shot_storyboard import router as shot_storyboard_router
from app.api.v1.structure import router as structure_router
from app.core.config import settings
from app.database.base import Base
from app.database.connection import engine, migrate_existing_schema
from app.models.feedback import (
    FeedbackAnalysis,
    FeedbackProposedEdit,
    FeedbackTask,
    ReviewAccessAttempt,
    ReviewAssessment,
    ReviewComment,
    ReviewerInvitation,
    ReviewSession,
)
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
from app.models.preproduction import (
    ProductionActivityLog,
    ProductionBreakdownScene,
    ProductionComment,
    ProductionInvitation,
    ProductionTeamMember,
)
from app.models.project import Character, Project, ProductionChecklistItem, Scene
from app.models.packaging import (
    ExportPackage,
    PitchDeck,
    PitchDocument,
    PitchDocumentVersion,
    ProjectPlan,
    ProtectionChecklist,
    QueryLetter,
)
from app.models.screenplay import RewriteReport, RewriteTask, Screenplay, ScreenplayVersion
from app.models.structure import StructureVersion, StructureWorkspace

Base.metadata.create_all(bind=engine)
migrate_existing_schema()

app = FastAPI(
    title="ScriptIt",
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
app.include_router(feedback_router)
app.include_router(packaging_router)
app.include_router(preproduction_router)
app.include_router(planning_router)
app.include_router(shooting_script_router)
app.include_router(shot_storyboard_router)
app.include_router(production_package_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Welcome to ScriptIt"}
