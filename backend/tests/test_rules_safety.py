"""Onur Oybak — A) Kural Tabanlı Ön Filtre Güvenlik Testleri (18 Deterministik Senaryo — Sıfır Alerjen Sızıntısı)"""
import pytest
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.ai.rules import filter_candidate_recipes
from app.models.recipe import Ingredient, Recipe, RecipeIngredient
from app.models.user import BlacklistItem
from app.services.budget import estimate_single_ingredient_cost


def _load_all_recipes(db):
    return db.scalars(
        select(Recipe).options(
            joinedload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .joinedload(Ingredient.price_info),
            joinedload(Recipe.recipe_ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .joinedload(Ingredient.market_products),
        )
    ).unique().all()


def _ing_by_name(db, name: str) -> Ingredient:
    return db.scalar(select(Ingredient).where(Ingredient.name == name))


def test_01_direct_ingredient_blacklist_eliminates_recipe(db_session):
    recipes = _load_all_recipes(db_session)
    egg = _ing_by_name(db_session, "Yumurta")
    bl = [BlacklistItem(user_id=1, ingredient_id=egg.id, ingredient=egg, reason="alerji")]
    res = filter_candidate_recipes(recipes, bl, ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı"], mode=1)
    assert all("Yumurta" not in [ri.ingredient.name for ri in c.recipe.recipe_ingredients] for c in res)


def test_02_direct_recipe_id_blacklist_eliminates_exact_recipe(db_session):
    recipes = _load_all_recipes(db_session)
    menemen = next(r for r in recipes if r.title == "Klasik Menemen")
    bl = [BlacklistItem(user_id=1, recipe_id=menemen.id, reason="sevmeme")]
    res = filter_candidate_recipes(recipes, bl, ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı"], mode=1)
    assert all(c.recipe.id != menemen.id for c in res)


def test_03_peanut_allergen_tag_blocks_peanut_cookie_zero_leakage(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="fıstık", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    titles = {c.recipe.title for c in res}
    assert "Fıstıklı Çikolatalı Kurabiye" not in titles


def test_04_tree_nut_allergen_blocks_both_walnut_and_peanut_recipes(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="kuruyemiş", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    titles = {c.recipe.title for c in res}
    assert "Fıstıklı Çikolatalı Kurabiye" not in titles
    assert "Cevizli Tahinli Enerji Topları" not in titles
    assert "Muzlu ve Ballı Yulaf Kasesi" not in titles  # Opsiyonel ceviz içerdiği için bile elenmeli!


def test_05_lactose_allergen_blocks_all_dairy_even_when_optional(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="laktoz", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    for cand in res:
        for ri in cand.recipe.recipe_ingredients:
            assert "laktoz" not in (ri.ingredient.allergen_tags or [])


def test_06_gluten_allergen_blocks_pasta_bread_flour_bulgur_oats(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="gluten", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    assert len(res) > 0
    for cand in res:
        for ri in cand.recipe.recipe_ingredients:
            assert "gluten" not in (ri.ingredient.allergen_tags or [])


def test_07_fish_seafood_allergen_blocks_tuna_salad(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="balık", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    assert all(c.recipe.title != "Ton Balıklı Akdeniz Salatası" for c in res)


def test_08_sesame_allergen_blocks_tahini_recipes(db_session):
    recipes = _load_all_recipes(db_session)
    bl = [BlacklistItem(user_id=1, allergen_tag="susam", reason="alerji")]
    all_pantry = [i.name for i in db_session.scalars(select(Ingredient)).all()]
    res = filter_candidate_recipes(recipes, bl, all_pantry, mode=1)
    assert all(c.recipe.title != "Cevizli Tahinli Enerji Topları" for c in res)


def test_09_mode1_accepts_recipe_with_zero_missing_mandatory(db_session):
    recipes = _load_all_recipes(db_session)
    res = filter_candidate_recipes(recipes, [], ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı"], mode=1)
    titles = {c.recipe.title for c in res}
    assert "Klasik Menemen" in titles
    assert all(len(c.missing_ingredients) == 0 for c in res)


def test_10_mode1_rejects_recipe_when_one_mandatory_is_missing(db_session):
    recipes = _load_all_recipes(db_session)
    res = filter_candidate_recipes(recipes, [], ["Yumurta", "Domates", "Yeşil Biber"], mode=1)
    titles = {c.recipe.title for c in res}
    assert "Klasik Menemen" not in titles  # Tereyağı eksik


def test_11_mode1_ignores_missing_optional_ingredients(db_session):
    recipes = _load_all_recipes(db_session)
    # Salçalı Ev Makarnası: Makarna + Domates Salçası zorunlu; Tereyağı ve Yoğurt opsiyonel
    res = filter_candidate_recipes(recipes, [], ["Makarna", "Domates Salçası"], mode=1)
    titles = {c.recipe.title for c in res}
    assert "Salçalı Ev Makarnası" in titles


def test_12_pantry_staples_are_assumed_available_automatically(db_session):
    recipes = _load_all_recipes(db_session)
    # Tane Tane Pirinç Pilavı zorunlu: Pirinç + Tereyağı (Su ve Tuz temel kiler olduğu için sorulmaz)
    res = filter_candidate_recipes(recipes, [], ["Pirinç", "Tereyağı"], mode=1)
    titles = {c.recipe.title for c in res}
    assert "Tane Tane Pirinç Pilavı" in titles


def test_13_mode2_accepts_one_or_two_missing_ingredients(db_session):
    recipes = _load_all_recipes(db_session)
    # Menemen için Tereyağı (1 eksik) ve Yeşil Biber (2 eksik) yokken Mod 2 kabul etmeli
    res = filter_candidate_recipes(recipes, [], ["Yumurta", "Domates"], mode=2)
    menemen_cands = [c for c in res if c.recipe.title == "Klasik Menemen"]
    assert len(menemen_cands) == 1
    assert len(menemen_cands[0].missing_ingredients) == 2


def test_14_mode2_rejects_zero_missing_and_three_or_more_missing(db_session):
    recipes = _load_all_recipes(db_session)
    res = filter_candidate_recipes(recipes, [], ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı"], mode=2)
    for c in res:
        assert 1 <= len(c.missing_ingredients) <= 2


def test_15_mode2_budget_filter_eliminates_expensive_missing_items(db_session):
    recipes = _load_all_recipes(db_session)
    cost_fn = lambda ing, q, u: estimate_single_ingredient_cost(db_session, ing, q, u)
    # Çok düşük bakiye (1.0 TL) verildiğinde eksik malzemeli hiçbir tarif bütçeyi geçememeli
    res = filter_candidate_recipes(
        recipes, [], ["Yumurta", "Domates"], mode=2, budget_tl=1.0, cost_estimator=cost_fn
    )
    assert len(res) == 0


def test_16_mode2_sufficient_budget_keeps_affordable_candidates(db_session):
    recipes = _load_all_recipes(db_session)
    cost_fn = lambda ing, q, u: estimate_single_ingredient_cost(db_session, ing, q, u)
    res = filter_candidate_recipes(
        recipes, [], ["Yumurta", "Domates"], mode=2, budget_tl=80.0, cost_estimator=cost_fn
    )
    assert len(res) >= 1
    assert all(c.estimated_missing_cost_tl <= 80.0 for c in res)


def test_17_turkish_case_and_diacritic_insensitivity_in_matching(db_session):
    recipes = _load_all_recipes(db_session)
    res = filter_candidate_recipes(recipes, [], ["yumurta", "domates", "yesil biber", "tereyagi"], mode=1)
    assert any(c.recipe.title == "Klasik Menemen" for c in res)


def test_18_invalid_mode_raises_value_error(db_session):
    recipes = _load_all_recipes(db_session)
    with pytest.raises(ValueError):
        filter_candidate_recipes(recipes, [], ["Yumurta"], mode=3)
