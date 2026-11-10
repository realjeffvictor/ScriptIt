from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as api_router
from app.database.base import Base
from app.database.connection import engine, migrate_existing_schema
from app.models.project import Character, Project

Base.metadata.create_all(bind=engine)
migrate_existing_schema()

app = FastAPI(
    title="ScriptForge",
    version="0.1.0",
    description="AI-powered scriptwriting and film production platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Welcome to ScriptForge"}
