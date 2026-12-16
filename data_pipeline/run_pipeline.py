"""Ahmet Yiğit Günay & Yunus Emre Çatakkaya — Uçtan Uca ETL Veri Hattı (Çevrimdışı & --live Canlı Market Senkronizasyonu)"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Dict, List

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT))

from data_pipeline.clean.price_cleaner import clean_and_normalize_prices, compute_average_prices
from data_pipeline.market.market_bots import MARKET_INFO_MAP, collect_all_market_prices
from data_pipeline.match.fuzzy_matcher import IngredientFuzzyMatcher
from data_pipeline.recipes.recipe_parser import parse_recipe_html


def _sync_live_prices_to_db(cleaned_df: pd.DataFrame) -> Dict[str, int]:
    """
    Canlı çekilen ve normalize edilen market fiyatlarını backend/tarifimcepte.db veritabanına işler:
    - Yeni marketleri (BİM, ŞOK, Tarım Kredi, Hakmar vb.) `markets` tablosuna ekler.
    - Güncel fiyat gelen malzemelerin `market_products` kayıtlarını canlı tekliflerle yeniler.
    - `refresh_ingredient_prices` ile IQR temizlikli `ingredient_prices` özetini günceller.
    """
    from app.database import Base, SessionLocal, engine
    from app.models.market import Market, MarketProduct
    from app.models.recipe import Ingredient
    from app.services.budget import canonicalize_tr, refresh_ingredient_prices
    from app.services.seed import seed_database_if_empty

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database_if_empty(db)

        # Market kayıtlarını hazırla / ekle
        market_by_name: Dict[str, Market] = {m.name: m for m in db.query(Market).all()}
        for m_key, (m_name, m_url, badge) in MARKET_INFO_MAP.items():
            if m_name not in market_by_name:
                m = Market(name=m_name, base_url=m_url, logo_badge=badge)
                db.add(m)
                db.flush()
                market_by_name[m_name] = m

        ing_by_name: Dict[str, Ingredient] = {i.name: i for i in db.query(Ingredient).all()}
        ing_by_canon: Dict[str, Ingredient] = {i.canonical: i for i in ing_by_name.values()}

        now = datetime.now(timezone.utc)
        rows_by_ing_id: Dict[int, List[dict]] = {}

        for row in cleaned_df.to_dict(orient="records"):
            ing_obj = None
            raw_ing_name = row.get("ingredient_name")
            if isinstance(raw_ing_name, str) and raw_ing_name in ing_by_name:
                ing_obj = ing_by_name[raw_ing_name]
            elif row.get("canonical_ingredient"):
                ing_obj = ing_by_canon.get(canonicalize_tr(str(row["canonical_ingredient"])))

            if ing_obj is None:
                continue

            mkt_name = str(row.get("market") or "").strip()
            if not mkt_name:
                continue
            if mkt_name not in market_by_name:
                m = Market(name=mkt_name, base_url="https://marketfiyati.org.tr", logo_badge="🛒")
                db.add(m)
                db.flush()
                market_by_name[mkt_name] = m

            rows_by_ing_id.setdefault(ing_obj.id, []).append(row)

        inserted_products = 0
        for ing_id, offers in rows_by_ing_id.items():
            # Bu malzeme için eski kayıtları temizleyip taze canlı fiyatları yaz
            db.query(MarketProduct).filter(MarketProduct.ingredient_id == ing_id).delete()
            for r in offers:
                mkt = market_by_name[str(r["market"])]
                norm_p = r.get("normalized_unit_price")
                if not isinstance(norm_p, (int, float)) or pd.isna(norm_p) or norm_p <= 0:
                    norm_p = float(r["price"])
                norm_u = str(r.get("normalized_unit") or ing_by_name[r["ingredient_name"]].unit or "kg")
                db.add(
                    MarketProduct(
                        market_id=mkt.id,
                        ingredient_id=ing_id,
                        raw_name=str(r["raw_name"])[:250],
                        price=round(float(r["price"]), 2),
                        unit_size=str(r.get("unit_size") or "1 adet")[:60],
                        normalized_unit_price=round(float(norm_p), 2),
                        normalized_unit=norm_u[:20],
                        match_confidence=1.0,
                        scraped_at=now,
                    )
                )
                inserted_products += 1

        db.commit()
        refreshed = refresh_ingredient_prices(db)
        return {
            "markets_total": len(market_by_name),
            "ingredients_updated": len(rows_by_ing_id),
            "products_inserted": inserted_products,
            "price_summaries_refreshed": refreshed,
        }
    finally:
        db.close()


def run_etl_pipeline(live_fetch: bool = False, save_to_db: bool = False) -> dict:
    """
    1. Market botlarından ham ürün verisini toplar (live_fetch=True ise tüm zincir marketlerden canlı).
    2. RapidFuzz + elle düzeltme tablosu ile standart malzemeye eşleştirir.
    3. Pandas/NumPy ile birim normalizasyonu ve IQR aykırı fiyat temizliği yapar.
    4. save_to_db=True ise canlı fiyatları backend/tarifimcepte.db veritabanına yazar.
    """
    ingredient_names = None
    if live_fetch:
        try:
            from app.database import Base, SessionLocal, engine
            from app.models.recipe import Ingredient
            from app.services.seed import seed_database_if_empty

            Base.metadata.create_all(bind=engine)
            db = SessionLocal()
            try:
                seed_database_if_empty(db)
                ingredient_names = [i.name for i in db.query(Ingredient).order_by(Ingredient.id.asc()).all()]
            finally:
                db.close()
        except Exception:
            ingredient_names = None

    raw_products = collect_all_market_prices(live_fetch=live_fetch, ingredient_names=ingredient_names)
    df = pd.DataFrame(raw_products)

    if live_fetch and "ingredient_name" in df.columns:
        from app.services.budget import canonicalize_tr

        df["canonical_ingredient"] = df["ingredient_name"].map(lambda x: canonicalize_tr(str(x)))
        df["match_confidence"] = 1.0

        # MarketFiyatı API'sinden gelen hazır birim fiyatları koru, eksik olanları hesapla
        fallback_clean = clean_and_normalize_prices(df.copy())
        if "normalized_unit_price" not in df.columns:
            df["normalized_unit_price"] = None
        if "normalized_unit" not in df.columns:
            df["normalized_unit"] = None
        df["normalized_unit_price"] = pd.to_numeric(df["normalized_unit_price"], errors="coerce")
        fallback_map = fallback_clean.set_index(["market", "raw_name"])["normalized_unit_price"].to_dict()
        fallback_unit_map = fallback_clean.set_index(["market", "raw_name"])["normalized_unit"].to_dict()
        for idx, row in df.iterrows():
            if pd.isna(row["normalized_unit_price"]) or float(row["normalized_unit_price"]) <= 0:
                key = (row["market"], row["raw_name"])
                df.at[idx, "normalized_unit_price"] = fallback_map.get(key, float(row["price"]))
                df.at[idx, "normalized_unit"] = fallback_unit_map.get(key, "kg")
        cleaned = df.dropna(subset=["normalized_unit_price"]).copy()
    else:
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

    db_stats = None
    if save_to_db and not cleaned.empty:
        db_stats = _sync_live_prices_to_db(cleaned)

    markets_seen = sorted(set(str(m) for m in df["market"].dropna().tolist())) if "market" in df.columns else []
    return {
        "mode": "live" if live_fetch else "offline",
        "markets_seen": markets_seen,
        "scraped_count": len(df),
        "matched_count": int(cleaned["canonical_ingredient"].notna().sum()),
        "average_prices": summary.to_dict(orient="records"),
        "sample_parsed_recipe": parsed_recipe["title"],
        "db_sync": db_stats,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="TarifimCepte Market Fiyatları ETL Veri Hattı")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Resmi MarketFiyatı API üzerinden tüm marketlerin canlı fiyatlarını çeker ve veritabanını günceller.",
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Canlı veriyi çeker ama veritabanına yazmaz (yalnızca terminal önizleme).",
    )
    args = parser.parse_args()

    result = run_etl_pipeline(live_fetch=args.live, save_to_db=(args.live and not args.no_db))
    title = "Canlı Market ETL Veri Hattı" if args.live else "Çevrimdışı ETL Veri Hattı"
    print(f"=== TarifimCepte {title} Tamamlandı ===")
    print(f"Marketler ({len(result['markets_seen'])}): {', '.join(result['markets_seen'])}")
    print(f"Toplanan market ürünü: {result['scraped_count']} | Eşleşen: {result['matched_count']}")
    if result.get("db_sync"):
        s = result["db_sync"]
        print(
            f"Veritabanı güncellendi -> Market: {s['markets_total']} | "
            f"Güncellenen malzeme: {s['ingredients_updated']} | "
            f"Canlı ürün kaydı: {s['products_inserted']}"
        )
    for row in result["average_prices"][:15]:
        print(
            f" - {row['canonical_ingredient']}: {row['avg_unit_price']} TL/{row['normalized_unit']} "
            f"({row['sample_count']} market)"
        )
    if len(result["average_prices"]) > 15:
        print(f" ... ve {len(result['average_prices']) - 15} malzeme daha güncellendi.")


if __name__ == "__main__":
    main()
