import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ProductionType(str, enum.Enum):
    FEATURE_FILM = "feature-film"
    TELEVISION_SERIES = "television-series"
    SHORT_FILM = "short-film"
    DOCUMENTARY = "documentary"


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    production_type: Mapped[ProductionType] = mapped_column(
        Enum(ProductionType),
        nullable=False,
        default=ProductionType.FEATURE_FILM,
    )
    genre: Mapped[str] = mapped_column(String(100), nullable=False, default="Drama")
    subgenre: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_duration: Mapped[str | None] = mapped_column(String(80), nullable=True)
    language: Mapped[str] = mapped_column(String(100), nullable=False, default="English")
    setting: Mapped[str | None] = mapped_column(String(200), nullable=True)
    historical_period: Mapped[str | None] = mapped_column(String(120), nullable=True)
    target_audience: Mapped[str | None] = mapped_column(String(120), nullable=True)
    genres: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    production_scale: Mapped[str | None] = mapped_column(String(40), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    community: Mapped[str | None] = mapped_column(String(160), nullable=True)
    time_period: Mapped[str | None] = mapped_column(String(120), nullable=True)
    number_of_seasons: Mapped[int | None] = mapped_column(Integer, nullable=True)
    episodes_per_season: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="story-development")
    archived: Mapped[bool] = mapped_column(default=False, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    logline: Mapped[str | None] = mapped_column(Text, nullable=True)
    premise: Mapped[str | None] = mapped_column(Text, nullable=True)
    theme: Mapped[str | None] = mapped_column(Text, nullable=True)
    synopsis: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenplay_outline: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenplay_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    production_overview: Mapped[str | None] = mapped_column(Text, nullable=True)
    shot_list: Mapped[str | None] = mapped_column(Text, nullable=True)
    storyboard_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    characters: Mapped[list["Character"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    production_checklist: Mapped[list["ProductionChecklistItem"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProductionChecklistItem.id",
    )
    scenes: Mapped[list["Scene"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Scene.position",
    )
    screenplay: Mapped["Screenplay | None"] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        uselist=False,
    )


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    age: Mapped[str | None] = mapped_column(String(30), nullable=True)
    role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    occupation: Mapped[str | None] = mapped_column(String(160), nullable=True)
    personality: Mapped[str | None] = mapped_column(Text, nullable=True)
    social_position: Mapped[str | None] = mapped_column(String(160), nullable=True)
    background: Mapped[str | None] = mapped_column(Text, nullable=True)
    goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_need: Mapped[str | None] = mapped_column(Text, nullable=True)
    fear: Mapped[str | None] = mapped_column(Text, nullable=True)
    weakness: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[str | None] = mapped_column(Text, nullable=True)
    motivations: Mapped[str | None] = mapped_column(Text, nullable=True)
    secrets: Mapped[str | None] = mapped_column(Text, nullable=True)
    relationships: Mapped[str | None] = mapped_column(Text, nullable=True)
    arc: Mapped[str | None] = mapped_column(Text, nullable=True)
    conflict: Mapped[str | None] = mapped_column(Text, nullable=True)
    character_function: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    project: Mapped[Project] = relationship(back_populates="characters")


class CharacterLink(Base):
    __tablename__ = "character_links"
    __table_args__ = (
        UniqueConstraint("project_id", "source_character_id", "target_character_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    source_character_id: Mapped[int] = mapped_column(Integer, ForeignKey("characters.id"), nullable=False)
    target_character_id: Mapped[int] = mapped_column(Integer, ForeignKey("characters.id"), nullable=False)
    relationship: Mapped[str] = mapped_column(String(240), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductionChecklistItem(Base):
    __tablename__ = "production_checklist_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False)
    task: Mapped[str] = mapped_column(String(200), nullable=False)
    completed: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    project: Mapped[Project] = relationship(back_populates="production_checklist")


class Scene(Base):
    __tablename__ = "scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    heading: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    time_of_day: Mapped[str | None] = mapped_column(String(40), nullable=True)
    beat: Mapped[str] = mapped_column(String(500), nullable=False)
    action: Mapped[str | None] = mapped_column(Text, nullable=True)
    characters: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    project: Mapped[Project] = relationship(back_populates="scenes")
