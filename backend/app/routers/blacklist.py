"""Onur Oybak — Kara Liste (Alerjen & Sevilmeyen Malzeme/Tarif) Uç Noktaları"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.recipe import Ingredient, Recipe
from app.models.user import BlacklistItem, User
from app.schemas.survey_blacklist import BlacklistCreateRequest, BlacklistItemOut
from app.security import get_current_user

router = APIRouter(prefix="/blacklist", tags=["Kara Liste & Alerji (Onur)"])


def _to_out(item: BlacklistItem) -> BlacklistItemOut:
    return BlacklistItemOut(
        id=item.id,
        ingredient_id=item.ingredient_id,
        ingredient_name=item.ingredient.name if item.ingredient else None,
        recipe_id=item.recipe_id,
        recipe_title=item.recipe.title if item.recipe else None,
        allergen_tag=item.allergen_tag,
        reason=item.reason,
        created_at=item.created_at,
    )


@router.get("", response_model=List[BlacklistItemOut])
def list_blacklist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient), joinedload(BlacklistItem.recipe))
        .where(BlacklistItem.user_id == current_user.id)
        .order_by(BlacklistItem.created_at.desc())
    ).all()
    return [_to_out(i) for i in items]


@router.post("", response_model=BlacklistItemOut, status_code=status.HTTP_201_CREATED)
def add_blacklist_item(
    payload: BlacklistCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.ingredient_id is None and payload.recipe_id is None and not (payload.allergen_tag or "").strip():
        raise HTTPException(
            status_code=400,
            detail="En az bir malzeme, tarif veya alerjen etiketi belirtilmelidir.",
        )

    if payload.ingredient_id is not None and db.get(Ingredient, payload.ingredient_id) is None:
        raise HTTPException(status_code=404, detail="Belirtilen malzeme bulunamadı.")

    if payload.recipe_id is not None and db.get(Recipe, payload.recipe_id) is None:
        raise HTTPException(status_code=404, detail="Belirtilen tarif bulunamadı.")

    clean_tag = payload.allergen_tag.strip().lower() if payload.allergen_tag else None
    existing = db.scalar(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient), joinedload(BlacklistItem.recipe))
        .where(
            BlacklistItem.user_id == current_user.id,
            BlacklistItem.ingredient_id == payload.ingredient_id,
            BlacklistItem.recipe_id == payload.recipe_id,
            BlacklistItem.allergen_tag == clean_tag,
        )
    )
    if existing is not None:
        return _to_out(existing)

    item = BlacklistItem(
        user_id=current_user.id,
        ingredient_id=payload.ingredient_id,
        recipe_id=payload.recipe_id,
        allergen_tag=clean_tag,
        reason=payload.reason,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    loaded = db.scalar(
        select(BlacklistItem)
        .options(joinedload(BlacklistItem.ingredient), joinedload(BlacklistItem.recipe))
        .where(BlacklistItem.id == item.id)
    )
    return _to_out(loaded)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_blacklist_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(BlacklistItem).where(
            BlacklistItem.id == item_id,
            BlacklistItem.user_id == current_user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Kara liste kaydı bulunamadı.")
    db.delete(item)
    db.commit()
    return None
