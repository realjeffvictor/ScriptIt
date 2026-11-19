from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class StructureWorkspace(Base):
    __tablename__ = "structure_workspaces"
    __table_args__ = (UniqueConstraint("project_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    bible_version_id: Mapped[int] = mapped_column(
        ForeignKey("story_bible_versions.id", ondelete="CASCADE"), nullable=False
    )
    document_bible_versions: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    framework: Mapped[str] = mapped_column(String(60), nullable=False, default="three-act")
    beats: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    beat_alternatives: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    beat_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not-started")
    treatment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    treatment_alternatives: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    treatment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not-started")
    scenes: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    outline_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not-started")
    seasons: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    episodes: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    selected_episode_id: Mapped[str | None] = mapped_column(String(80))
    documentary_items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    consistency_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    versions: Mapped[list["StructureVersion"]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
        order_by="StructureVersion.created_at.desc()",
    )


class StructureVersion(Base):
    __tablename__ = "structure_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("structure_workspaces.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(40), nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workspace: Mapped[StructureWorkspace] = relationship(back_populates="versions")
