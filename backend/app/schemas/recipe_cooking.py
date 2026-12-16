"""Tarif Detayı, Adım Adım Pişirme Oturumu ve Öneri Şemaları (Yunus Emre & Ali Efe)"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RecipeIngredientOut(BaseModel):
    ingredient_id: int
    name: str
    canonical: str
    quantity: float
    unit: str
    is_optional: bool
    is_pantry_staple: bool
    allergen_tags: List[str] = Field(default_factory=list)
    estimated_cost_tl: Optional[float] = None


class RecipeStepOut(BaseModel):
    step_no: int
    instruction: str
    timer_sec: Optional[int] = None
    tip: Optional[str] = None


class MoodScoreOut(BaseModel):
    mood: str
    score: float
    source: str


class RecipeDetailOut(BaseModel):
    id: int
    title: str
    category: str
    description: str
    servings: int
    prep_min: int
    difficulty: str
    calories: int
    image_emoji: str
    source_url: Optional[str] = None
    ingredients: List[RecipeIngredientOut]
    steps: List[RecipeStepOut]
    mood_tags: List[MoodScoreOut] = Field(default_factory=list)
    total_estimated_cost_tl: float = 0.0


class CookingSessionStartRequest(BaseModel):
    recipe_id: int


class CookingAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=400)


class CookingStepGuideOut(BaseModel):
    session_id: int
    recipe_id: int
    recipe_title: str
    current_step: int
    total_steps: int
    status: str
    raw_instruction: str
    friendly_narration: str
    chef_tip: Optional[str] = None
    timer_sec: Optional[int] = None
    llm_source: str  # ollama | local_smart_fallback
    ingredients: List[RecipeIngredientOut] = Field(default_factory=list)
    qa_history: List[Dict[str, Any]] = Field(default_factory=list)


class CookingAskResponse(BaseModel):
    session_id: int
    step_no: int
    question: str
    answer: str
    safety_filtered: bool = False
    llm_source: str
    qa_history: List[Dict[str, Any]] = Field(default_factory=list)


class RecommendationRequest(BaseModel):
    available_ingredients: List[str] = Field(default_factory=list)
    mode: Literal[1, 2] = 1
    budget_tl: Optional[float] = Field(default=None, ge=0)
    mood: str = Field(default="mutlu")
    top_k: int = Field(default=5, ge=1, le=10)


class MissingIngredientCostOut(BaseModel):
    ingredient_id: int
    name: str
    quantity: float
    unit: str
    estimated_cost_tl: float
    cheapest_market: Optional[str] = None
    cheapest_product: Optional[str] = None
    package_price_tl: Optional[float] = None


class RecommendedRecipeCardOut(BaseModel):
    recipe_id: int
    title: str
    category: str
    description: str
    image_emoji: str
    servings: int
    prep_min: int
    difficulty: str
    calories: int
    rank_score: float
    mood_match_score: float
    coverage_ratio: float
    survey_affinity_score: float
    matched_ingredients: List[str]
    missing_ingredients: List[MissingIngredientCostOut]
    estimated_missing_cost_tl: float
    explanation: str


class RecommendationResponse(BaseModel):
    log_id: int
    mode: int
    mood: str
    budget_tl: Optional[float] = None
    total_candidates_evaluated: int
    passed_rule_filter_count: int
    recommendations: List[RecommendedRecipeCardOut]


class RecommendationFeedbackRequest(BaseModel):
    chosen_recipe_id: Optional[int] = None
    rating: int = Field(..., ge=1, le=5)
    note: Optional[str] = Field(default=None, max_length=300)


class RecommendationFeedbackResponse(BaseModel):
    log_id: int
    chosen_id: Optional[int] = None
    feedback: int
    message: str
