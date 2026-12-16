"""Yunus Emre Çatakkaya — Tarif Detayı ve İnteraktif Adım Adım Pişirme Rehberi Uç Noktaları"""
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.ai.llm_guide import answer_cooking_question, narrate_cooking_step
from app.database import get_db
from app.models.market import MarketProduct
from app.models.recipe import CookingSession, Ingredient, Recipe, RecipeIngredient
from app.models.user import BlacklistItem, User
from app.schemas.recipe_cooking import (
    CookingAskRequest,
    CookingAskResponse,
    CookingSessionStartRequest,
    CookingStepGuideOut,
    MoodScoreOut,
    RecipeDetailOut,
    RecipeIngredientOut,
    RecipeStepOut,
)
from app.security import get_current_user
from app.services.budget import canonicalize_tr, estimate_single_ingredient_cost

router = APIRouter(tags=["Tarif & Adım Adım Rehber (Yunus Emre)"])


def _load_recipe_full(db: Session, recipe_id: int) -> Recipe:
    recipe = db.scalar(
        select(Recipe)
        .options(
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .joinedload(Ingredient.price_info),
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.market_products)
            .joinedload(MarketProduct.market),
            selectinload(Recipe.steps),
            selectinload(Recipe.mood_tags),
        )
        .where(Recipe.id == recipe_id)
    )
    if recipe is None:
        raise HTTPException(status_code=404, detail="Tarif bulunamadı.")
    return recipe


def _recipe_to_detail(db: Session, recipe: Recipe) -> RecipeDetailOut:
    ing_outs: List[RecipeIngredientOut] = []
    total_cost = 0.0
    for ri in recipe.recipe_ingredients:
        ing = ri.ingredient
        if ing is None:
            continue
        _, est_c, _, _, _, _ = estimate_single_ingredient_cost(db, ing, ri.quantity, ri.unit)
        if not ing.is_pantry_staple:
            total_cost += est_c
        ing_outs.append(
            RecipeIngredientOut(
                ingredient_id=ing.id,
                name=ing.name,
                canonical=ing.canonical,
                quantity=ri.quantity,
                unit=ri.unit,
                is_optional=ri.is_optional,
                is_pantry_staple=ing.is_pantry_staple,
                allergen_tags=ing.allergen_tags or [],
                estimated_cost_tl=est_c,
            )
        )

    steps_sorted = sorted(recipe.steps, key=lambda s: s.step_no)
    return RecipeDetailOut(
        id=recipe.id,
        title=recipe.title,
        category=recipe.category,
        description=recipe.description,
        servings=recipe.servings,
        prep_min=recipe.prep_min,
        difficulty=recipe.difficulty,
        calories=recipe.calories,
        image_emoji=recipe.image_emoji,
        source_url=recipe.source_url,
        ingredients=ing_outs,
        steps=[
            RecipeStepOut(
                step_no=s.step_no,
                instruction=s.instruction,
                timer_sec=s.timer_sec,
                tip=s.tip,
            )
            for s in steps_sorted
        ],
        mood_tags=[
            MoodScoreOut(mood=m.mood, score=m.score, source=m.source)
            for m in sorted(recipe.mood_tags, key=lambda t: t.score, reverse=True)
        ],
        total_estimated_cost_tl=round(total_cost, 2),
    )


@router.get("/recipes", response_model=List[RecipeDetailOut])
def list_recipes(
    q: str = Query(default=""),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    recipes = db.scalars(
        select(Recipe)
        .options(
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .joinedload(Ingredient.price_info),
            selectinload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.market_products)
            .joinedload(MarketProduct.market),
            selectinload(Recipe.steps),
            selectinload(Recipe.mood_tags),
        )
        .order_by(Recipe.id.asc())
    ).all()

    q_c = canonicalize_tr(q)
    filtered = []
    for r in recipes:
        if category and r.category != category:
            continue
        if q_c and q_c not in canonicalize_tr(r.title) and q_c not in canonicalize_tr(r.category):
            continue
        filtered.append(_recipe_to_detail(db, r))
    return filtered


@router.get("/recipes/{recipe_id}", response_model=RecipeDetailOut)
def get_recipe_detail(recipe_id: int, db: Session = Depends(get_db)):
    recipe = _load_recipe_full(db, recipe_id)
    return _recipe_to_detail(db, recipe)


def _build_session_guide_response(
    db: Session,
    session_obj: CookingSession,
    user_id: int,
) -> CookingStepGuideOut:
    recipe = _load_recipe_full(db, session_obj.recipe_id)
    steps_sorted = sorted(recipe.steps, key=lambda s: s.step_no)
    if not steps_sorted:
        raise HTTPException(status_code=400, detail="Bu tarifin pişirme adımı bulunmuyor.")

    idx = max(1, min(session_obj.current_step, len(steps_sorted)))
    step = steps_sorted[idx - 1]

    blacklist_items = db.scalars(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient))
        .where(BlacklistItem.user_id == user_id)
    ).all()

    narration, llm_src = narrate_cooking_step(
        recipe=recipe,
        step=step,
        total_steps=len(steps_sorted),
        blacklist_items=list(blacklist_items),
    )

    ing_outs = [
        RecipeIngredientOut(
            ingredient_id=ri.ingredient.id,
            name=ri.ingredient.name,
            canonical=ri.ingredient.canonical,
            quantity=ri.quantity,
            unit=ri.unit,
            is_optional=ri.is_optional,
            is_pantry_staple=ri.ingredient.is_pantry_staple,
            allergen_tags=ri.ingredient.allergen_tags or [],
        )
        for ri in recipe.recipe_ingredients
        if ri.ingredient is not None
    ]

    return CookingStepGuideOut(
        session_id=session_obj.id,
        recipe_id=recipe.id,
        recipe_title=recipe.title,
        current_step=idx,
        total_steps=len(steps_sorted),
        status=session_obj.status,
        raw_instruction=step.instruction,
        friendly_narration=narration,
        chef_tip=step.tip,
        timer_sec=step.timer_sec,
        llm_source=llm_src,
        ingredients=ing_outs,
        qa_history=session_obj.qa_history_json or [],
    )


def _get_user_session(db: Session, session_id: int, user_id: int) -> CookingSession:
    cs = db.scalar(
        select(CookingSession).where(
            CookingSession.id == session_id,
            CookingSession.user_id == user_id,
        )
    )
    if cs is None:
        raise HTTPException(status_code=404, detail="Pişirme oturumu bulunamadı.")
    return cs


@router.post(
    "/cooking-sessions",
    response_model=CookingStepGuideOut,
    status_code=status.HTTP_201_CREATED,
)
def start_cooking_session(
    payload: CookingSessionStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = _load_recipe_full(db, payload.recipe_id)
    cs = CookingSession(
        user_id=current_user.id,
        recipe_id=recipe.id,
        current_step=1,
        status="active",
        qa_history_json=[],
    )
    db.add(cs)
    db.commit()
    db.refresh(cs)
    return _build_session_guide_response(db, cs, current_user.id)


@router.get("/cooking-sessions/{session_id}", response_model=CookingStepGuideOut)
def get_cooking_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cs = _get_user_session(db, session_id, current_user.id)
    return _build_session_guide_response(db, cs, current_user.id)


@router.post("/cooking-sessions/{session_id}/next", response_model=CookingStepGuideOut)
def next_cooking_step(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cs = _get_user_session(db, session_id, current_user.id)
    recipe = _load_recipe_full(db, cs.recipe_id)
    total = len(recipe.steps)

    if cs.current_step < total:
        cs.current_step += 1
    else:
        cs.status = "completed"
    cs.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(cs)
    return _build_session_guide_response(db, cs, current_user.id)


@router.post("/cooking-sessions/{session_id}/prev", response_model=CookingStepGuideOut)
def prev_cooking_step(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cs = _get_user_session(db, session_id, current_user.id)
    if cs.current_step > 1:
        cs.current_step -= 1
    cs.status = "active"
    cs.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(cs)
    return _build_session_guide_response(db, cs, current_user.id)


@router.post("/cooking-sessions/{session_id}/ask", response_model=CookingAskResponse)
def ask_in_cooking_session(
    session_id: int,
    payload: CookingAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cs = _get_user_session(db, session_id, current_user.id)
    recipe = _load_recipe_full(db, cs.recipe_id)
    steps_sorted = sorted(recipe.steps, key=lambda s: s.step_no)
    step = steps_sorted[max(0, min(cs.current_step - 1, len(steps_sorted) - 1))]

    blacklist_items = db.scalars(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient))
        .where(BlacklistItem.user_id == current_user.id)
    ).all()

    answer, filtered, src = answer_cooking_question(
        recipe=recipe,
        step=step,
        question=payload.question,
        blacklist_items=list(blacklist_items),
    )

    history = list(cs.qa_history_json or [])
    history.append({
        "step_no": step.step_no,
        "question": payload.question,
        "answer": answer,
        "safety_filtered": filtered,
        "llm_source": src,
    })
    cs.qa_history_json = history
    cs.updated_at = datetime.now(timezone.utc)
    db.commit()

    return CookingAskResponse(
        session_id=cs.id,
        step_no=step.step_no,
        question=payload.question,
        answer=answer,
        safety_filtered=filtered,
        llm_source=src,
        qa_history=history,
    )
