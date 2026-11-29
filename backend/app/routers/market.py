"""Ahmet Yiğit Günay — Market Ortalama Fiyat Arama ve Bütçe Tahmin Uç Noktaları"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.market import MarketProduct
from app.models.recipe import Ingredient
from app.schemas.market_budget import (
    BudgetEstimateRequest,
    BudgetEstimateResponse,
    IngredientPriceOut,
    MarketOfferOut,
    MarketSearchResponse,
)
from app.services.budget import canonicalize_tr, estimate_budget

router = APIRouter(tags=["Market & Bütçe (Ahmet)"])


def _ingredient_to_price_out(ing: Ingredient) -> IngredientPriceOut:
    p = ing.price_info
    offers = [
        MarketOfferOut(
            id=mp.id,
            market_name=mp.market.name if mp.market else "Market",
            market_badge=mp.market.logo_badge if mp.market else "🛒",
            raw_name=mp.raw_name,
            package_price=mp.price,
            unit_size=mp.unit_size,
            normalized_unit_price=mp.normalized_unit_price,
            normalized_unit=mp.normalized_unit,
            match_confidence=mp.match_confidence,
            scraped_at=mp.scraped_at,
        )
        for mp in sorted(ing.market_products, key=lambda x: x.price)
    ]
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    return IngredientPriceOut(
        ingredient_id=ing.id,
        ingredient_name=ing.name,
        canonical=ing.canonical,
        category=ing.category,
        unit=p.unit if p else ing.unit,
        avg_unit_price=p.avg_unit_price if p else 0.0,
        min_unit_price=p.min_unit_price if p else 0.0,
        max_unit_price=p.max_unit_price if p else 0.0,
        sample_count=p.sample_count if p else len(offers),
        updated_at=p.updated_at if p else now,
        offers=offers,
    )


@router.get("/market/ingredients", response_model=List[IngredientPriceOut])
def list_all_ingredients_with_prices(db: Session = Depends(get_db)):
    ings = db.scalars(
        select(Ingredient)
        .options(
            joinedload(Ingredient.price_info),
            joinedload(Ingredient.market_products).joinedload(MarketProduct.market),
        )
        .order_by(Ingredient.name.asc())
    ).unique().all()
    return [_ingredient_to_price_out(i) for i in ings]


@router.get("/market/search", response_model=MarketSearchResponse)
def search_market_prices(
    q: str = Query(default="", description="Aranacak ürün veya malzeme adı (ör. süt, makarna, tavuk)"),
    db: Session = Depends(get_db),
):
    ings = db.scalars(
        select(Ingredient)
        .options(
            joinedload(Ingredient.price_info),
            joinedload(Ingredient.market_products).joinedload(MarketProduct.market),
        )
        .order_by(Ingredient.name.asc())
    ).unique().all()

    q_canon = canonicalize_tr(q)
    if q_canon:
        filtered = []
        for ing in ings:
            if (
                q_canon in canonicalize_tr(ing.name)
                or q_canon in ing.canonical
                or q_canon in canonicalize_tr(ing.category)
                or any(q_canon in canonicalize_tr(mp.raw_name) for mp in ing.market_products)
            ):
                filtered.append(ing)
        ings = filtered

    items = [_ingredient_to_price_out(i) for i in ings]
    return MarketSearchResponse(query=q, total_count=len(items), items=items)


@router.get("/market/ingredients/{ingredient_id}/price", response_model=IngredientPriceOut)
def get_ingredient_price_detail(ingredient_id: int, db: Session = Depends(get_db)):
    ing = db.scalar(
        select(Ingredient)
        .options(
            joinedload(Ingredient.price_info),
            joinedload(Ingredient.market_products).joinedload(MarketProduct.market),
        )
        .where(Ingredient.id == ingredient_id)
    )
    if ing is None:
        raise HTTPException(status_code=404, detail="Malzeme bulunamadı.")
    return _ingredient_to_price_out(ing)


@router.post("/budget/estimate", response_model=BudgetEstimateResponse)
def post_budget_estimate(payload: BudgetEstimateRequest, db: Session = Depends(get_db)):
    return estimate_budget(db=db, items=payload.items, budget_tl=payload.budget_tl)
