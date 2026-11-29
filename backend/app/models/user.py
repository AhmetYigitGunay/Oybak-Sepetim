"""Çekirdek Kullanıcı, Anket ve Kara Liste Modelleri (Onur Oybak)"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    survey_answers: Mapped[List["SurveyAnswer"]] = relationship(
        "SurveyAnswer", back_populates="user", cascade="all, delete-orphan"
    )
    blacklist_items: Mapped[List["BlacklistItem"]] = relationship(
        "BlacklistItem", back_populates="user", cascade="all, delete-orphan"
    )
    recommendation_logs: Mapped[List["RecommendationLog"]] = relationship(
        "RecommendationLog", back_populates="user", cascade="all, delete-orphan"
    )
    cooking_sessions: Mapped[List["CookingSession"]] = relationship(
        "CookingSession", back_populates="user", cascade="all, delete-orphan"
    )


class SurveyQuestion(Base):
    __tablename__ = "survey_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    mood: Mapped[str] = mapped_column(String(50), nullable=False)
    question_text: Mapped[str] = mapped_column(String(500), nullable=False)
    options_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class SurveyAnswer(Base):
    __tablename__ = "survey_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("survey_questions.id", ondelete="CASCADE"), nullable=False)
    mood: Mapped[str] = mapped_column(String(50), nullable=False)
    answer_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user: Mapped["User"] = relationship("User", back_populates="survey_answers")
    question: Mapped["SurveyQuestion"] = relationship("SurveyQuestion")


class BlacklistItem(Base):
    __tablename__ = "blacklist_items"
    __table_args__ = (
        Index("ix_blacklist_items_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    ingredient_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=True
    )
    recipe_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), nullable=True
    )
    allergen_tag: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    reason: Mapped[str] = mapped_column(String(30), nullable=False, default="alerji")  # alerji | sevmeme
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="blacklist_items")
    ingredient: Mapped[Optional["Ingredient"]] = relationship("Ingredient")
    recipe: Mapped[Optional["Recipe"]] = relationship("Recipe")
