"""Onur Oybak — A) Kural Tabanlı Ön Filtre (Deterministik, Sıfır Alerjen Sızıntısı)"""
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set

from app.config import settings
from app.models.recipe import Ingredient, Recipe
from app.models.user import BlacklistItem
from app.services.budget import canonicalize_tr


# Bilinen alerjen anahtar eşlemeleri (etiket genişletme)
ALLERGEN_SYNONYMS: Dict[str, Set[str]] = {
    "fistik": {"fistik", "yer fistigi", "kuruyemis"},
    "yer fistigi": {"fistik", "yer fistigi"},
    "ceviz": {"ceviz", "ceviz ici", "kuruyemis"},
    "kuruyemis": {"kuruyemis", "fistik", "ceviz", "findik", "badem"},
    "sut": {"sut", "laktoz"},
    "laktoz": {"laktoz", "sut"},
    "gluten": {"gluten", "bugday"},
    "yumurta": {"yumurta"},
    "balik": {"balik", "deniz_urunu", "ton baligi"},
    "deniz_urunu": {"balik", "deniz_urunu"},
    "soya": {"soya"},
    "susam": {"susam", "tahin"},
}


@dataclass
class MissingIngredientDetail:
    ingredient: Ingredient
    quantity: float
    unit: str
    estimated_cost_tl: float = 0.0
    cheapest_market: Optional[str] = None
    cheapest_product: Optional[str] = None
    package_price_tl: Optional[float] = None


@dataclass
class FilteredCandidate:
    recipe: Recipe
    matched_ingredients: List[str] = field(default_factory=list)
    missing_ingredients: List[MissingIngredientDetail] = field(default_factory=list)
    total_mandatory_count: int = 0
    coverage_ratio: float = 1.0
    estimated_missing_cost_tl: float = 0.0


def _build_blacklist_sets(blacklist_items: List[BlacklistItem]):
    blocked_recipe_ids: Set[int] = set()
    blocked_ingredient_ids: Set[int] = set()
    blocked_allergens: Set[str] = set()
    blocked_names: Set[str] = set()

    for item in blacklist_items:
        if item.recipe_id is not None:
            blocked_recipe_ids.add(item.recipe_id)
        if item.ingredient_id is not None:
            blocked_ingredient_ids.add(item.ingredient_id)
            if item.ingredient is not None:
                blocked_names.add(canonicalize_tr(item.ingredient.name))
                blocked_names.add(canonicalize_tr(item.ingredient.canonical))
                for tag in (item.ingredient.allergen_tags or []):
                    blocked_allergens.add(canonicalize_tr(tag))
        if item.allergen_tag:
            canon_tag = canonicalize_tr(item.allergen_tag)
            blocked_allergens.add(canon_tag)
            blocked_names.add(canon_tag)
            for syn in ALLERGEN_SYNONYMS.get(canon_tag, set()):
                blocked_allergens.add(canonicalize_tr(syn))

    return blocked_recipe_ids, blocked_ingredient_ids, blocked_allergens, blocked_names


def recipe_violates_blacklist(
    recipe: Recipe,
    blocked_recipe_ids: Set[int],
    blocked_ingredient_ids: Set[int],
    blocked_allergens: Set[str],
    blocked_names: Set[str],
) -> bool:
    """
    Tarifin kendisi veya içerdiği herhangi bir malzeme (zorunlu ya da opsiyonel!)
    kullanıcının kara listesinde / alerjen etiketlerinde yer alıyorsa kesin olarak True döner.
    """
    if recipe.id in blocked_recipe_ids:
        return True

    title_canon = canonicalize_tr(recipe.title)
    for b_name in blocked_names:
        if b_name and len(b_name) >= 3 and b_name in title_canon.split():
            return True

    for ri in recipe.recipe_ingredients:
        ing = ri.ingredient
        if ing is None:
            continue
        if ing.id in blocked_ingredient_ids:
            return True
        ing_canon = canonicalize_tr(ing.canonical or ing.name)
        if ing_canon in blocked_names:
            return True
        for b_name in blocked_names:
            if b_name and len(b_name) >= 3 and (b_name == ing_canon or b_name in ing_canon.split()):
                return True
        ing_allergens = {canonicalize_tr(t) for t in (ing.allergen_tags or [])}
        if ing_allergens.intersection(blocked_allergens):
            return True

    return False


# Kısa günlük kullanım adlarından standart malzeme anahtarına güvenli eşleme
INGREDIENT_ALIASES: Dict[str, str] = {
    "seker": "toz seker",
    "biber": "yesil biber",
    "sogan": "kuru sogan",
    "salca": "domates salcasi",
    "peynir": "beyaz peynir",
    "kasar": "kasar peyniri",
    "tavuk": "tavuk gogsu",
    "kiyma": "dana kiyma",
    "cikolata": "bitter cikolata",
    "yulaf": "yulaf ezmesi",
    "ceviz": "ceviz ici",
    "fistik": "yer fistigi",
    "mercimek": "kirmizi mercimek",
    "misir": "konserve misir",
}


def _user_has_ingredient(ing_canon: str, user_have_set: Set[str]) -> bool:
    if ing_canon in user_have_set:
        return True
    for u_ing in user_have_set:
        if INGREDIENT_ALIASES.get(u_ing) == ing_canon:
            return True
    return False


def filter_candidate_recipes(
    recipes: List[Recipe],
    blacklist_items: List[BlacklistItem],
    available_ingredients: List[str],
    mode: int = 1,
    budget_tl: Optional[float] = None,
    cost_estimator: Optional[Callable[[Ingredient, float, str], tuple]] = None,
    pantry_staples: Optional[List[str]] = None,
) -> List[FilteredCandidate]:
    """
    Deterministik Kural Filtresi (PDF Bölüm 3.2-A):
    - Kara listedeki malzeme/alerjen/tarifleri kesinlikle eler.
    - Mod 1: eksik zorunlu malzeme sayısı == 0 (temel kiler malzemeleri var sayılır).
    - Mod 2: 1 <= eksik zorunlu malzeme sayısı <= 2 VE (budget_tl verilmişse) toplam eksik maliyet <= budget_tl.
    """
    if mode not in (1, 2):
        raise ValueError("Mod yalnızca 1 veya 2 olabilir.")

    blocked_r_ids, blocked_i_ids, blocked_allergens, blocked_names = _build_blacklist_sets(blacklist_items)

    staples_set = {
        canonicalize_tr(s)
        for s in (pantry_staples if pantry_staples is not None else settings.pantry_staples_list)
    }
    user_have_set = {canonicalize_tr(x) for x in available_ingredients if x and x.strip()}

    passed: List[FilteredCandidate] = []

    for recipe in recipes:
        # 1. Güvenlik: Kara liste ve alerjen kontrolü (asla esnetilmez)
        if recipe_violates_blacklist(recipe, blocked_r_ids, blocked_i_ids, blocked_allergens, blocked_names):
            continue

        matched_names: List[str] = []
        missing_details: List[MissingIngredientDetail] = []
        mandatory_non_staple_count = 0

        for ri in recipe.recipe_ingredients:
            ing = ri.ingredient
            if ing is None:
                continue
            ing_canon = canonicalize_tr(ing.canonical or ing.name)
            is_staple = bool(ing.is_pantry_staple or ing_canon in staples_set)

            # Kullanıcının elindeki malzemeyle eşleşiyor mu? (tam ad veya güvenli kısa ad)
            in_user_pantry = _user_has_ingredient(ing_canon, user_have_set)

            if ri.is_optional:
                if in_user_pantry:
                    matched_names.append(ing.name)
                continue

            if is_staple:
                matched_names.append(ing.name)
                continue

            mandatory_non_staple_count += 1
            if in_user_pantry:
                matched_names.append(ing.name)
            else:
                est_cost = 0.0
                cheap_mkt, cheap_prod, pkg_price = None, None, None
                if cost_estimator is not None:
                    _, est_cost, _, cheap_mkt, cheap_prod, pkg_price = cost_estimator(
                        ing, ri.quantity, ri.unit
                    )
                else:
                    avg_p = ing.price_info.avg_unit_price if ing.price_info else 40.0
                    est_cost = round(max(2.0, avg_p * 0.15), 2)

                missing_details.append(
                    MissingIngredientDetail(
                        ingredient=ing,
                        quantity=ri.quantity,
                        unit=ri.unit,
                        estimated_cost_tl=est_cost,
                        cheapest_market=cheap_mkt,
                        cheapest_product=cheap_prod,
                        package_price_tl=pkg_price,
                    )
                )

        missing_count = len(missing_details)

        # 2. Mod kısıtları
        if mode == 1:
            if missing_count != 0:
                continue
        elif mode == 2:
            if not (1 <= missing_count <= 2):
                continue

        # 3. Bütçe kısıtı (Mod 2)
        total_missing_cost = round(sum(m.estimated_cost_tl for m in missing_details), 2)
        if mode == 2 and budget_tl is not None and total_missing_cost > budget_tl:
            continue

        denom = max(mandatory_non_staple_count, 1)
        coverage = round((denom - missing_count) / denom, 4)

        passed.append(
            FilteredCandidate(
                recipe=recipe,
                matched_ingredients=matched_names,
                missing_ingredients=missing_details,
                total_mandatory_count=mandatory_non_staple_count,
                coverage_ratio=coverage,
                estimated_missing_cost_tl=total_missing_cost,
            )
        )

    return passed
