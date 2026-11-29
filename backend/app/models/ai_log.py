"""Duygu Etiketleri ve Öneri Logları Modelleri (Ali Efe Ayhan)"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RecipeMoodTag(Base):
    __tablename__ = "recipe_mood_tags"
    __table_args__ = (
        Index("ix_recipe_mood_tags_recipe_mood", "recipe_id", "mood"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    mood: Mapped[str] = mapped_column(String(50), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="model")  # el | model

    recipe: Mapped["Recipe"] = relationship("Recipe", back_populates="mood_tags")


class RecommendationLog(Base):
    __tablename__ = "recommendation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    result_ids: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    chosen_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True
    )
    feedback: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5 yıldız puanı
    feedback_note: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="recommendation_logs")
    chosen_recipe: Mapped[Optional["Recipe"]] = relationship("Recipe")
