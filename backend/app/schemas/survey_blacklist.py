"""Anket ve Kara Liste Pydantic Şemaları (Onur Oybak)"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class SurveyQuestionOut(BaseModel):
    id: int
    code: str
    mood: str
    question_text: str
    options_json: List[str]
    display_order: int

    model_config = ConfigDict(from_attributes=True)


class SurveyAnswerItemIn(BaseModel):
    question_id: int
    mood: str
    preferred_categories: List[str] = Field(default_factory=list)
    avoid_categories: List[str] = Field(default_factory=list)
    notes: Optional[str] = None


class SurveySubmissionRequest(BaseModel):
    answers: List[SurveyAnswerItemIn]


class SurveyAnswerOut(BaseModel):
    id: int
    question_id: int
    question_text: str
    mood: str
    answer_json: Dict[str, Any]
    updated_at: Optional[datetime] = None


class BlacklistCreateRequest(BaseModel):
    ingredient_id: Optional[int] = None
    recipe_id: Optional[int] = None
    allergen_tag: Optional[str] = None
    reason: Literal["alerji", "sevmeme"] = "alerji"


class BlacklistItemOut(BaseModel):
    id: int
    ingredient_id: Optional[int] = None
    ingredient_name: Optional[str] = None
    recipe_id: Optional[int] = None
    recipe_title: Optional[str] = None
    allergen_tag: Optional[str] = None
    reason: str
    created_at: datetime
