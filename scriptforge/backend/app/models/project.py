import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class ProductionType(str, enum.Enum):
    FEATURE_FILM = "feature-film"
    TELEVISION_SERIES = "television-series"
    SHORT_FILM = "short-film"
    DOCUMENTARY = "documentary"


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    production_type: Mapped[ProductionType] = mapped_column(
        Enum(ProductionType),
        nullable=False,
        default=ProductionType.FEATURE_FILM,
    )
    genre: Mapped[str] = mapped_column(String(100), nullable=False, default="Drama")
    language: Mapped[str] = mapped_column(String(100), nullable=False, default="English")
    target_audience: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="story-development")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
