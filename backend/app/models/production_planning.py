from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

# Money is stored in minor units (kobo, cents, pence) as integers to avoid rounding errors.


class ProductionBudget(Base):
    __tablename__ = "production_budgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="NGN")  # NGN | USD | GBP
    contingency_percent: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class BudgetLine(Base):
    __tablename__ = "budget_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    department: Mapped[str] = mapped_column(String(80), nullable=False, default="Unassigned")
    description: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    unit: Mapped[str] = mapped_column(String(40), nullable=False, default="item")
    unit_cost_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # estimate = AI or rough guess, quoted = vendor quote received, confirmed = paid or agreed
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="estimate")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")  # manual | ai
    scene_id: Mapped[int | None] = mapped_column(
        ForeignKey("production_breakdown_scenes.id", ondelete="SET NULL"), nullable=True
    )
    shooting_day_id: Mapped[int | None] = mapped_column(
        ForeignKey("shooting_days.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ShootingDay(Base):
    __tablename__ = "shooting_days"
    __table_args__ = (UniqueConstraint("project_id", "day_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    shoot_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    location: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    call_time: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    wrap_time: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")  # planned | shot | cancelled
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ShootingDayScene(Base):
    __tablename__ = "shooting_day_scenes"
    __table_args__ = (UniqueConstraint("shooting_day_id", "scene_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shooting_day_id: Mapped[int] = mapped_column(
        ForeignKey("shooting_days.id", ondelete="CASCADE"), index=True
    )
    scene_id: Mapped[int] = mapped_column(
        ForeignKey("production_breakdown_scenes.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CallSheet(Base):
    __tablename__ = "call_sheets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shooting_day_id: Mapped[int] = mapped_column(
        ForeignKey("shooting_days.id", ondelete="CASCADE"), unique=True, index=True
    )
    # crew_call, weather, nearest_hospital, parking, cast_calls[], department_notes, ...
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DayReport(Base):
    __tablename__ = "day_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    shooting_day_id: Mapped[int] = mapped_column(
        ForeignKey("shooting_days.id", ondelete="CASCADE"), unique=True, index=True
    )
    # scenes_completed[], scenes_partial[], pages_shot, setups, overtime, incidents, notes, ...
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
