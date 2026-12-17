"""Ahmet Yiğit Günay — Canlı E-Market Fiyat İstemcisi (Resmi MarketFiyatı API: Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi, Hakmar)"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import re
from typing import Dict, List, Optional, Tuple
import httpx

MARKETFIYATI_SEARCH_URL = "https://api.marketfiyati.org.tr/api/v2/search"

MARKET_INFO_MAP: Dict[str, Tuple[str, str, str]] = {
    "migros": ("Migros Sanal Market", "https://www.migros.com.tr", "🟠"),
    "a101": ("A101 Kapıda", "https://www.a101.com.tr", "🔵"),
    "carrefour": ("CarrefourSA Online", "https://www.carrefoursa.com", "🔴"),
    "bim": ("BİM", "https://www.bim.com.tr", "🟡"),
    "sok": ("ŞOK Market", "https://www.sokmarket.com.tr", "🟣"),
    "tarim_kredi": ("Tarım Kredi Kooperatif", "https://www.tkkoop.com.tr", "🟢"),
    "hakmar": ("Hakmar Express", "https://www.hakmarexpress.com.tr", "🟤"),
}

# Kısa veya çok anlamlı malzeme adları için daha isabetli API arama sorguları
LIVE_SEARCH_QUERIES: Dict[str, str] = {
    "Su": "su 1.5 lt",
    "Tuz": "sofra tuzu 750 g",
    "Sıvı Yağ": "ayçiçek yağı 1 lt",
    "Karabiber": "karabiber 50 g",
    "Zeytinyağı": "sızma zeytinyağı 500 ml",
    "Tereyağı": "tereyağı 250 g",
    "Süt": "tam yağlı süt 1 lt",
    "Yoğurt": "yoğurt 1 kg",
    "Beyaz Peynir": "tam yağlı beyaz peynir",
    "Kaşar Peyniri": "taze kaşar peyniri",
    "Krema": "sıvı krema 200 ml",
    "Yumurta": "yumurta 15'li",
    "Domates": "domates kg",
    "Yeşil Biber": "yeşil biber",
    "Kuru Soğan": "kuru soğan",
    "Sarımsak": "sarımsak",
    "Patates": "patates",
    "Salatalık": "salatalık",
    "Limon": "limon",
    "Ispanak": "ıspanak",
    "Mantar": "kültür mantar",
    "Patlıcan": "patlıcan",
    "Havuç": "havuç",
    "Maydanoz": "maydanoz",
    "Muz": "muz",
    "Tavuk Göğsü": "piliç bonfile",
    "Dana Kıyma": "dana kıyma",
    "Sucuk": "dana sucuk",
    "Ton Balığı": "ton balığı",
    "Makarna": "makarna 500 g",
    "Pirinç": "baldo pirinç 1 kg",
    "Kırmızı Mercimek": "kırmızı mercimek 1 kg",
    "Bulgur": "pilavlık bulgur 1 kg",
    "Nohut": "nohut 1 kg",
    "Yulaf Ezmesi": "yulaf ezmesi 500 g",
    "Un": "buğday unu 1 kg",
    "Ekmek": "ekmek",
    "Domates Salçası": "domates salçası 830 g",
    "Toz Şeker": "toz şeker 1 kg",
    "Kakao": "kakao 100 g",
    "Bitter Çikolata": "bitter çikolata",
    "Bal": "çiçek balı",
    "Ceviz İçi": "ceviz içi",
    "Yer Fıstığı": "yer fıstığı",
    "Tahin": "tahin 300 g",
    "Konserve Mısır": "konserve mısır",
}

EXCLUDE_WORDS = (
    "harc", "bulyon", "cips", "kraker", "biskuvi", "gofret", "kek ",
    "bebek", "kedi", "kopek", "sabun", "sampuan", "deterjan", "corba",
    "dondurma", "sakiz", "sekerleme", "aroma", "esans", "tozu",
)


def _normalize_market_display(market_key: str) -> str:
    key = (market_key or "").strip().lower()
    if key in MARKET_INFO_MAP:
        return MARKET_INFO_MAP[key][0]
    return key.replace("_", " ").title() or "Diğer Market"


def _parse_unit_price_unit(unit_price_str: str, default_unit: str = "kg") -> str:
    txt = (unit_price_str or "").lower()
    if "/lt" in txt or "/l" in txt:
        return "l"
    if "/kg" in txt:
        return "kg"
    if "/ad" in txt:
        return "adet"
    return default_unit


def _fetch_single_ingredient(
    client: httpx.Client,
    ing_name: str,
    page_size: int,
    now_iso: str,
) -> List[Dict[str, object]]:
    query = LIVE_SEARCH_QUERIES.get(ing_name, ing_name)
    try:
        resp = client.post(
            MARKETFIYATI_SEARCH_URL,
            json={"keywords": query, "pages": 0, "size": page_size},
        )
        if resp.status_code != 200:
            return []
        content = (resp.json() or {}).get("content") or []
    except Exception:
        return []

    ing_lower = ing_name.lower()
    candidates_by_market: Dict[str, List[Dict[str, object]]] = {}

    for rank_idx, prod in enumerate(content):
        title = str(prod.get("title") or "").strip()
        if not title:
            continue
        t_low = title.lower()
        if any(ew in t_low for ew in EXCLUDE_WORDS if ew.strip() not in ing_lower):
            continue
        vol = str(prod.get("refinedVolumeOrWeight") or "").strip()
        depots = prod.get("productDepotInfoList") or []
        for dep in depots:
            price = dep.get("price")
            if not isinstance(price, (int, float)) or price <= 0:
                continue
            mkt_key = str(dep.get("marketAdi") or "").strip().lower()
            if not mkt_key:
                continue
            mkt_display = _normalize_market_display(mkt_key)
            unit_price_val = dep.get("unitPriceValue")
            unit_price_str = str(dep.get("unitPrice") or "")
            norm_unit = _parse_unit_price_unit(unit_price_str)

            if not vol:
                m = re.search(r"(\d+(?:[.,]\d+)?\s*(?:kg|g|gr|l|lt|ml|adet|li|'li))", title, re.IGNORECASE)
                vol_clean = m.group(1) if m else "1 adet"
            else:
                vol_clean = vol

            cand = {
                "ingredient_name": ing_name,
                "market_key": mkt_key,
                "market": mkt_display,
                "raw_name": title,
                "price": round(float(price), 2),
                "unit_size": vol_clean,
                "normalized_unit_price": round(float(unit_price_val), 2)
                if isinstance(unit_price_val, (int, float)) and unit_price_val > 0
                else None,
                "normalized_unit": norm_unit,
                "scraped_at": now_iso,
                "_rank": rank_idx,
            }
            candidates_by_market.setdefault(mkt_display, []).append(cand)

    selected: List[Dict[str, object]] = []
    for cands in candidates_by_market.values():
        best = min(cands, key=lambda c: (int(c["_rank"]), float(c["price"])))
        best.pop("_rank", None)
        selected.append(best)
    return selected


def fetch_live_market_prices(
    ingredient_names: Optional[List[str]] = None,
    page_size: int = 12,
    max_workers: int = 6,
) -> List[Dict[str, object]]:
    """
    Resmi açık veri kaynağı MarketFiyatı API (api.marketfiyati.org.tr) üzerinden
    Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi ve Hakmar canlı fiyatlarını
    paralel olarak çeker.
    """
    names = ingredient_names or list(LIVE_SEARCH_QUERIES.keys())
    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, object]] = []

    headers = {
        "User-Agent": "TarifimCepte/1.0",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=12.0, follow_redirects=True, headers=headers) as client:
        with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(names)))) as pool:
            futures = [
                pool.submit(_fetch_single_ingredient, client, name, page_size, now_iso)
                for name in names
            ]
            for fut in as_completed(futures):
                try:
                    results.extend(fut.result())
                except Exception:
                    continue

    return results


def collect_all_market_prices(
    ingredient_names: Optional[List[str]] = None,
) -> List[Dict[str, object]]:
    """Tüm zincir marketlerin güncel fiyatlarını doğrudan canlı MarketFiyatı API'sinden toplar."""
    return fetch_live_market_prices(ingredient_names=ingredient_names)
