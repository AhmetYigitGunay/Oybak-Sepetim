"""Ahmet Yiğit Günay — Maliyet / Bütçe Hesaplama ve Ortalama Fiyat Yenileme Servisi"""
from datetime import datetime, timezone
import math
from typing import Dict, List, Optional, Tuple
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.market import IngredientPrice, MarketProduct
from app.models.recipe import Ingredient
from app.schemas.market_budget import BudgetEstimateResponse, BudgetItemRequest, BudgetLineOut


TURKISH_CHAR_MAP = str.maketrans({
    "ç": "c", "Ç": "c",
    "ğ": "g", "Ğ": "g",
    "ı": "i", "I": "i", "İ": "i",
    "ö": "o", "Ö": "o",
    "ş": "s", "Ş": "s",
    "ü": "u", "Ü": "u",
})


def canonicalize_tr(text: str) -> str:
    """Türkçe malzeme adını standart anahtara dönüştürür (ör. 'Tavuk Göğsü ' -> 'tavuk gogsu')."""
    cleaned = (text or "").strip().translate(TURKISH_CHAR_MAP).lower()
    cleaned = unicodedata.normalize("NFKD", cleaned)
    cleaned = "".join(ch for ch in cleaned if ch.isalnum() or ch == " ")
    return " ".join(cleaned.split())


def convert_to_standard_unit(quantity: float, from_unit: str, target_standard_unit: str) -> float:
    """
    Tarifteki miktar/birimi malzemenin standart fiyat birimine (kg, l, adet) çevirir.
    Örn: 250 g -> 0.25 kg, 200 ml -> 0.2 l, 2 yemek kaşığı -> ~0.03 kg/l.
    """
    u = canonicalize_tr(from_unit)
    target = canonicalize_tr(target_standard_unit)

    if target == "kg":
        if u in ("kg", "kilogram"):
            return quantity
        if u in ("g", "gr", "gram"):
            return quantity / 1000.0
        if u in ("su bardagi", "bardak"):
            return quantity * 0.18
        if u in ("cay bardagi",):
            return quantity * 0.09
        if u in ("yemek kasigi", "kasik"):
            return quantity * 0.015
        if u in ("tatli kasigi",):
            return quantity * 0.007
        if u in ("cay kasigi", "tutam"):
            return quantity * 0.003
        if u in ("adet", "orta boy", "dis", "dilim", "demet", "paket"):
            if u == "dis":
                return quantity * 0.005
            if u == "dilim":
                return quantity * 0.03
            if u == "demet":
                return quantity * 0.10
            return quantity * 0.12
        return quantity * 0.10

    if target == "l":
        if u in ("l", "lt", "litre"):
            return quantity
        if u in ("ml", "mililitre", "cc"):
            return quantity / 1000.0
        if u in ("su bardagi", "bardak"):
            return quantity * 0.20
        if u in ("cay bardagi",):
            return quantity * 0.10
        if u in ("yemek kasigi", "kasik"):
            return quantity * 0.015
        if u in ("tatli kasigi",):
            return quantity * 0.005
        return quantity * 0.20

    # target == 'adet'
    if u in ("adet", "orta boy", "dilim", "paket", "kutu"):
        return quantity
    if u in ("g", "gr", "gram"):
        return max(0.25, quantity / 60.0)
    if u in ("kg", "kilogram"):
        return quantity * 15.0
    return quantity


def refresh_ingredient_prices(db: Session) -> int:
    """
    market_products tablosundaki normalize birim fiyatlardan IQR aykırı değer temizliği yaparak
    ingredient_prices tablosunu günceller.
    """
    products = db.scalars(
        select(MarketProduct).where(MarketProduct.ingredient_id.is_not(None))
    ).all()

    grouped: Dict[int, List[MarketProduct]] = {}
    for mp in products:
        if mp.ingredient_id is not None:
            grouped.setdefault(mp.ingredient_id, []).append(mp)

    updated_count = 0
    now = datetime.now(timezone.utc)

    for ing_id, items in grouped.items():
        prices = sorted(p.normalized_unit_price for p in items if p.normalized_unit_price > 0)
        if not prices:
            continue

        # IQR tabanlı aykırı değer filtresi (4+ örnek varsa)
        if len(prices) >= 4:
            q1 = prices[len(prices) // 4]
            q3 = prices[(len(prices) * 3) // 4]
            iqr = max(q3 - q1, 0.01)
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            filtered = [p for p in prices if low <= p <= high]
            if filtered:
                prices = filtered

        avg_p = round(sum(prices) / len(prices), 2)
        min_p = round(min(prices), 2)
        max_p = round(max(prices), 2)
        unit = items[0].normalized_unit

        existing = db.get(IngredientPrice, ing_id)
        if existing:
            existing.avg_unit_price = avg_p
            existing.min_unit_price = min_p
            existing.max_unit_price = max_p
            existing.unit = unit
            existing.sample_count = len(prices)
            existing.updated_at = now
        else:
            db.add(
                IngredientPrice(
                    ingredient_id=ing_id,
                    avg_unit_price=avg_p,
                    min_unit_price=min_p,
                    max_unit_price=max_p,
                    unit=unit,
                    sample_count=len(prices),
                    updated_at=now,
                )
            )
        updated_count += 1

    db.commit()
    return updated_count


def estimate_single_ingredient_cost(
    db: Session,
    ingredient: Ingredient,
    quantity: float,
    unit: str,
) -> Tuple[float, float, str, Optional[str], Optional[str], Optional[float]]:
    """
    Tek bir eksik malzeme için marketten alınabilecek paket birimine göre maliyeti döndürür.
    Tarif porsiyonuna bölmez; en uygun market paketinden kaç adet alınması gerektiğini hesaplar.
    Dönüş: (normalized_qty, estimated_cost_tl, std_unit, cheapest_market, cheapest_product_name, cheapest_pkg_price)
    """
    price_row = ingredient.price_info or db.get(IngredientPrice, ingredient.id)
    std_unit = price_row.unit if price_row else ingredient.unit
    avg_unit_price = price_row.avg_unit_price if price_row else 50.0

    norm_qty = convert_to_standard_unit(quantity, unit, std_unit)

    cheapest_market = None
    cheapest_name = None
    cheapest_pkg_price = None

    offers = ingredient.market_products
    if offers:
        best = min(offers, key=lambda o: o.price)
        cheapest_market = best.market.name if best.market else None
        cheapest_name = best.raw_name
        cheapest_pkg_price = round(best.price, 2)

        pkg_std_qty = (
            best.price / best.normalized_unit_price
            if best.normalized_unit_price and best.normalized_unit_price > 0
            else 1.0
        )
        packs_needed = max(1, math.ceil((norm_qty / max(pkg_std_qty, 1e-6)) - 1e-6))
        est_cost = round(packs_needed * best.price, 2)
    else:
        packs_needed = max(1, math.ceil(norm_qty - 1e-6))
        est_cost = round(packs_needed * avg_unit_price, 2)

    return round(norm_qty, 3), est_cost, std_unit, cheapest_market, cheapest_name, cheapest_pkg_price


def estimate_budget(
    db: Session,
    items: List[BudgetItemRequest],
    budget_tl: Optional[float] = None,
) -> BudgetEstimateResponse:
    """POST /budget/estimate ve Mod 2 öneri motoru tarafından kullanılan bütçe servisi."""
    lines: List[BudgetLineOut] = []
    total_cost = 0.0
    package_total = 0.0

    all_ingredients = db.scalars(select(Ingredient)).all()
    by_id = {ing.id: ing for ing in all_ingredients}
    by_canon = {ing.canonical: ing for ing in all_ingredients}

    for req_item in items:
        ing: Optional[Ingredient] = None
        if req_item.ingredient_id is not None:
            ing = by_id.get(req_item.ingredient_id)
        if ing is None and req_item.ingredient_name:
            canon = canonicalize_tr(req_item.ingredient_name)
            ing = by_canon.get(canon)
            if ing is None:
                for cand_canon, cand_ing in by_canon.items():
                    if canon in cand_canon or cand_canon in canon:
                        ing = cand_ing
                        break

        if ing is None:
            continue

        norm_qty, est_cost, std_unit, cheap_mkt, cheap_name, cheap_pkg = estimate_single_ingredient_cost(
            db, ing, req_item.quantity, req_item.unit
        )
        avg_price = ing.price_info.avg_unit_price if ing.price_info else 50.0
        lines.append(
            BudgetLineOut(
                ingredient_id=ing.id,
                ingredient_name=ing.name,
                requested_quantity=req_item.quantity,
                requested_unit=req_item.unit,
                normalized_quantity=norm_qty,
                standard_unit=std_unit,
                avg_unit_price=avg_price,
                estimated_cost_tl=est_cost,
                cheapest_market=cheap_mkt,
                cheapest_package_name=cheap_name,
                cheapest_package_price=cheap_pkg,
            )
        )
        total_cost += est_cost
        package_total += est_cost

    total_cost = round(total_cost, 2)
    package_total = round(package_total, 2)
    within = True if budget_tl is None else (total_cost <= budget_tl)
    remaining = None if budget_tl is None else round(budget_tl - total_cost, 2)

    return BudgetEstimateResponse(
        lines=lines,
        total_estimated_cost_tl=total_cost,
        package_purchase_total_tl=package_total,
        budget_tl=budget_tl,
        within_budget=within,
        remaining_budget_tl=remaining,
    )
