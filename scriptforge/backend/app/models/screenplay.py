from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Screenplay(Base):
    __tablename__ = "screenplays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), unique=True, index=True)
    elements: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False, default=list)
    title_page: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    settings: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    versions: Mapped[list["ScreenplayVersion"]] = relationship(
        back_populates="screenplay",
        cascade="all, delete-orphan",
        order_by="ScreenplayVersion.created_at.desc()",
    )
    project: Mapped["Project"] = relationship(back_populates="screenplay")


class ScreenplayVersion(Base):
    __tablename__ = "screenplay_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    screenplay_id: Mapped[int] = mapped_column(ForeignKey("screenplays.id"), index=True)
    elements: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False)
    title_page: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    settings: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    screenplay: Mapped[Screenplay] = relationship(back_populates="versions")


class RewriteReport(Base):
    __tablename__ = "rewrite_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    screenplay_id: Mapped[int] = mapped_column(ForeignKey("screenplays.id"), index=True)
    pass_name: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="complete")
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    recommendations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    source_version_id: Mapped[int] = mapped_column(ForeignKey("screenplay_versions.id"), nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RewriteTask(Base):
    __tablename__ = "rewrite_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("rewrite_reports.id"), index=True)
    recommendation_id: Mapped[str] = mapped_column(String(80), nullable=False)
    scene_number: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
