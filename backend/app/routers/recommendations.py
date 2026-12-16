"""Ali Efe Ayhan — Tarif Öneri Motoru (A: Kural Filtresi -> Maliyet -> B: Puanlama) Uç Noktaları"""
import json
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.ai.ranker import ranker_engine
from app.ai.rules import filter_candidate_recipes
from app.config import REPO_ROOT
from app.database import get_db
from app.models.ai_log import RecommendationLog
from app.models.market import MarketProduct
from app.models.recipe import Ingredient, Recipe, RecipeIngredient
from app.models.user import BlacklistItem, SurveyAnswer, User
from app.schemas.recipe_cooking import (
    MissingIngredientCostOut,
    RecommendationFeedbackRequest,
    RecommendationFeedbackResponse,
    RecommendationRequest,
    RecommendationResponse,
    RecommendedRecipeCardOut,
)
from app.security import get_current_user
from app.services.budget import estimate_single_ingredient_cost

router = APIRouter(prefix="/recommendations", tags=["Öneri Motoru (Ali Efe)"])


@router.post("", response_model=RecommendationResponse)
def create_recommendations(
    payload: RecommendationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 1. Kullanıcının kara listesini ve anket tercihlerini oku
    blacklist_items = db.scalars(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient), joinedload(BlacklistItem.recipe))
        .where(BlacklistItem.user_id == current_user.id)
    ).all()

    survey_answers = db.scalars(
        select(SurveyAnswer).where(SurveyAnswer.user_id == current_user.id)
    ).all()

    # 2. Tüm aday tarifleri Kartezyen çarpım olmadan (selectinload) hızlıca yükle
    all_recipes = db.scalars(
        select(Recipe).options(
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .joinedload(Ingredient.price_info),
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.market_products)
            .joinedload(MarketProduct.market),
            selectinload(Recipe.mood_tags),
        )
    ).all()

    def _cost_fn(ing: Ingredient, qty: float, u: str):
        return estimate_single_ingredient_cost(db, ing, qty, u)

    # 3. A) Deterministik Kural Filtresi (Kara liste + Alerjen + Mod 1/Mod 2 + Bütçe)
    passed_candidates = filter_candidate_recipes(
        recipes=all_recipes,
        blacklist_items=list(blacklist_items),
        available_ingredients=payload.available_ingredients,
        mode=payload.mode,
        budget_tl=payload.budget_tl,
        cost_estimator=_cost_fn,
    )

    # 4. B) Duygu + Sıralama Modeli ile En İyi 5 Tarifi Seç
    ranked = ranker_engine.rank_candidates(
        candidates=passed_candidates,
        target_mood=payload.mood,
        survey_answers=list(survey_answers),
        budget_tl=payload.budget_tl,
        top_k=payload.top_k,
    )

    cards = []
    result_ids = []
    for cand, rank_score, mood_score, survey_score, explanation in ranked:
        r = cand.recipe
        result_ids.append(r.id)
        cards.append(
            RecommendedRecipeCardOut(
                recipe_id=r.id,
                title=r.title,
                category=r.category,
                description=r.description,
                image_emoji=r.image_emoji,
                servings=r.servings,
                prep_min=r.prep_min,
                difficulty=r.difficulty,
                calories=r.calories,
                rank_score=rank_score,
                mood_match_score=mood_score,
                coverage_ratio=cand.coverage_ratio,
                survey_affinity_score=survey_score,
                matched_ingredients=cand.matched_ingredients,
                missing_ingredients=[
                    MissingIngredientCostOut(
                        ingredient_id=m.ingredient.id,
                        name=m.ingredient.name,
                        quantity=m.quantity,
                        unit=m.unit,
                        estimated_cost_tl=m.estimated_cost_tl,
                        cheapest_market=m.cheapest_market,
                        cheapest_product=m.cheapest_product,
                        package_price_tl=m.package_price_tl,
                    )
                    for m in cand.missing_ingredients
                ],
                estimated_missing_cost_tl=cand.estimated_missing_cost_tl,
                explanation=explanation,
            )
        )

    # 5. recommendation_logs tablosuna kaydet (B3 sürekli iyileştirme verisi)
    rec_log = RecommendationLog(
        user_id=current_user.id,
        request_json=payload.model_dump(),
        result_ids=result_ids,
    )
    db.add(rec_log)
    db.commit()
    db.refresh(rec_log)

    return RecommendationResponse(
        log_id=rec_log.id,
        mode=payload.mode,
        mood=payload.mood,
        budget_tl=payload.budget_tl,
        total_candidates_evaluated=len(all_recipes),
        passed_rule_filter_count=len(passed_candidates),
        recommendations=cards,
    )


@router.post("/{log_id}/feedback", response_model=RecommendationFeedbackResponse)
def submit_recommendation_feedback(
    log_id: int,
    payload: RecommendationFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec_log = db.scalar(
        select(RecommendationLog).where(
            RecommendationLog.id == log_id,
            RecommendationLog.user_id == current_user.id,
        )
    )
    if rec_log is None:
        raise HTTPException(status_code=404, detail="Öneri kaydı bulunamadı.")

    rec_log.chosen_id = payload.chosen_recipe_id
    rec_log.feedback = payload.rating
    rec_log.feedback_note = payload.note
    db.commit()

    return RecommendationFeedbackResponse(
        log_id=rec_log.id,
        chosen_id=rec_log.chosen_id,
        feedback=rec_log.feedback,
        message="Geri bildiriminiz kaydedildi; sıralama modelinin iyileştirilmesinde kullanılacaktır.",
    )


@router.get("/metrics", response_model=Dict[str, Any])
def get_ml_evaluation_metrics():
    models_dir = REPO_ROOT / "ml" / "models"
    out: Dict[str, Any] = {}
    for key, fname in (
        ("mood_classifier", "mood_metrics.json"),
        ("ranker", "ranker_metrics.json"),
        ("llm_guide", "llm_metrics.json"),
    ):
        fpath = models_dir / fname
        if fpath.exists():
            out[key] = json.loads(fpath.read_text(encoding="utf-8"))
    return out
