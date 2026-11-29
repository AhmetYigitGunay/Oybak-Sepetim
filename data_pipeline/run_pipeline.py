"""Ahmet Yiğit Günay & Yunus Emre Çatakkaya — Uçtan Uca ETL Veri Hattı ve Haftalık Zamanlayıcı"""
from pathlib import Path
import sys
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT))

from data_pipeline.clean.price_cleaner import clean_and_normalize_prices, compute_average_prices
from data_pipeline.market.market_bots import collect_all_market_prices
from data_pipeline.match.fuzzy_matcher import IngredientFuzzyMatcher
from data_pipeline.recipes.recipe_parser import parse_recipe_html


def run_etl_pipeline() -> dict:
    """
    1. Market botlarından (Migros + A101) ham ürün verisini toplar.
    2. RapidFuzz + elle düzeltme tablosu ile standart malzemeye eşleştirir.
    3. Pandas/NumPy ile birim normalizasyonu ve IQR aykırı fiyat temizliği yapar.
    4. Ortalama malzeme fiyat özetini ve örnek tarif ayrıştırma çıktısını döndürür.
    """
    raw_products = collect_all_market_prices(live_fetch=False)
    df = pd.DataFrame(raw_products)

    canonical_list = [
        "sut", "yogurt", "makarna", "yumurta", "domates salcasi",
        "tavuk gogsu", "sivi yag", "zeytinyagi", "ton baligi", "yulaf ezmesi", "bitter cikolata",
    ]
    matcher = IngredientFuzzyMatcher(canonical_list)
    matches = [matcher.match(str(name)) for name in df["raw_name"]]
    df["canonical_ingredient"] = [m[0] for m in matches]
    df["match_confidence"] = [m[1] for m in matches]

    cleaned = clean_and_normalize_prices(df)
    summary = compute_average_prices(cleaned)
    parsed_recipe = parse_recipe_html()

    return {
        "scraped_count": len(df),
        "matched_count": int(cleaned["canonical_ingredient"].notna().sum()),
        "average_prices": summary.to_dict(orient="records"),
        "sample_parsed_recipe": parsed_recipe["title"],
    }


if __name__ == "__main__":
    result = run_etl_pipeline()
    print("=== TarifimCepte Çevrimdışı ETL Veri Hattı Tamamlandı ===")
    print(f"Toplanan market ürünü: {result['scraped_count']} | Eşleşen: {result['matched_count']}")
    for row in result["average_prices"]:
        print(f" - {row['canonical_ingredient']}: {row['avg_unit_price']} TL/{row['normalized_unit']} ({row['sample_count']} market)")
    print(f"Örnek ayrıştırılan tarif: {result['sample_parsed_recipe']}")
