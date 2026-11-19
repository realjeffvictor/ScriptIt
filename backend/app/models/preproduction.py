from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


ROLE_DEFAULT_PERMISSIONS = {
    "Project Owner": {
        "script": "approve",
        "story_documents": "approve",
        "breakdown": "approve",
        "element_lists": "approve",
        "reports": "approve",
        "production_notes": "approve",
        "team_management": "approve",
    },
    "Writer": {
        "script": "edit",
        "story_documents": "view",
        "breakdown": "comment",
        "element_lists": "comment",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Co-writer": {
        "script": "edit",
        "story_documents": "view",
        "breakdown": "comment",
        "element_lists": "comment",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Producer": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "approve",
        "element_lists": "approve",
        "reports": "approve",
        "production_notes": "comment",
        "team_management": "none",
    },
    "Executive Producer": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "approve",
        "element_lists": "approve",
        "reports": "approve",
        "production_notes": "comment",
        "team_management": "none",
    },
    "Director": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "approve",
        "element_lists": "edit",
        "reports": "approve",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Assistant Director": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "edit",
        "element_lists": "edit",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Production Manager": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "edit",
        "element_lists": "edit",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Script Supervisor": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "view",
        "element_lists": "view",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Cinematographer": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "view",
        "element_lists": "view",
        "reports": "view",
        "production_notes": "edit",
        "team_management": "none",
    },
    "Reviewer": {
        "script": "view",
        "story_documents": "view",
        "breakdown": "none",
        "element_lists": "none",
        "reports": "none",
        "production_notes": "none",
        "team_management": "none",
    },
}


class ProductionInvitation(Base):
    __tablename__ = "production_invitations"
    __table_args__ = (UniqueConstraint("project_id", "email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="Producer")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductionTeamMember(Base):
    __tablename__ = "production_team_members"
    __table_args__ = (UniqueConstraint("project_id", "email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="Producer")
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProductionBreakdownScene(Base):
    __tablename__ = "production_breakdown_scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("screenplay_versions.id", ondelete="CASCADE"), index=True)
    scene_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    heading: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    time_of_day: Mapped[str | None] = mapped_column(String(80), nullable=True)
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    day_night: Mapped[str] = mapped_column(String(30), nullable=False, default="day")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cast_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="not-started")
    approval_state: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    raw_script: Mapped[str] = mapped_column(Text, nullable=False, default="")
    elements: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProductionComment(Base):
    __tablename__ = "production_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    scene_id: Mapped[int | None] = mapped_column(ForeignKey("production_breakdown_scenes.id", ondelete="CASCADE"), nullable=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("production_comments.id", ondelete="CASCADE"), nullable=True)
    author_email: Mapped[str] = mapped_column(String(320), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="general")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProductionActivityLog(Base):
    __tablename__ = "production_activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    actor_email: Mapped[str] = mapped_column(String(320), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
