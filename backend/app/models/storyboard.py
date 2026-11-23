from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Shot(Base):
    __tablename__ = "shot_list_shots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    scene_ref: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    scene_heading: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    shot_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    shot_size: Mapped[str] = mapped_column(String(40), nullable=False, default="Medium Shot")
    camera_angle: Mapped[str] = mapped_column(String(60), nullable=False, default="Eye level")
    camera_movement: Mapped[str] = mapped_column(String(60), nullable=False, default="Static")
    subject: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    composition: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lens: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    lighting: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    audio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    purpose: Mapped[str] = mapped_column(Text, nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed")  # proposed | approved | rejected
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")  # manual | suggested
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StoryboardSettings(Base):
    __tablename__ = "storyboard_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True
    )
    look: Mapped[str] = mapped_column(String(10), nullable=False, default="sketch")  # sketch | color
    style_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class StoryboardFrame(Base):
    __tablename__ = "storyboard_frames"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    shot_id: Mapped[int | None] = mapped_column(ForeignKey("shot_list_shots.id", ondelete="SET NULL"), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scene_ref: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    visual_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    character_positioning: Mapped[str] = mapped_column(Text, nullable=False, default="")
    camera_framing: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    environment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lighting: Mapped[str] = mapped_column(Text, nullable=False, default="")
    action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audio_ref: Mapped[str] = mapped_column(Text, nullable=False, default="")
    directors_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")  # draft | approved
    selected_image_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StoryboardImage(Base):
    __tablename__ = "storyboard_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    frame_id: Mapped[int] = mapped_column(ForeignKey("storyboard_frames.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(80), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="upload")  # upload | ai
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
