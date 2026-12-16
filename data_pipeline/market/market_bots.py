"""Ahmet Yiğit Günay — E-Market Fiyat Botları (Canlı MarketFiyatı API: Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi, Hakmar + Çevrimdışı Yedek)"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Dict, List, Optional, Tuple
from bs4 import BeautifulSoup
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

# Kısa veya çok anlamlı malzeme adları için daha isabetli arama sorguları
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

SAMPLE_MIGROS_HTML = """
<div class="product-list">
  <article class="product-card" data-market="Migros Sanal Market">
    <h3 class="product-name">Pınar Tam Yağlı Süt 1 L</h3>
    <span class="product-price">39,50 TL</span>
    <span class="product-unit">1 L</span>
  </article>
  <article class="product-card" data-market="Migros Sanal Market">
    <h3 class="product-name">Filiz Burgu Makarna 500 g</h3>
    <span class="product-price">23,90 TL</span>
    <span class="product-unit">500 g</span>
  </article>
  <article class="product-card" data-market="Migros Sanal Market">
    <h3 class="product-name">Keskinoğlu Orta Boy Yumurta 15'li</h3>
    <span class="product-price">79,50 TL</span>
    <span class="product-unit">15 adet</span>
  </article>
  <article class="product-card" data-market="Migros Sanal Market">
    <h3 class="product-name">Tat Domates Salçası 830 g</h3>
    <span class="product-price">58,90 TL</span>
    <span class="product-unit">830 g</span>
  </article>
</div>
"""

SAMPLE_A101_HTML = """
<div class="products">
  <div class="item-box">
    <div class="name">Birşah Tam Yağlı Süt 1 L</div>
    <div class="price">34,50 ₺</div>
    <div class="size">1 L</div>
  </div>
  <div class="item-box">
    <div class="name">Oba Spagetti Makarna 500 g</div>
    <div class="price">19,75 ₺</div>
    <div class="size">500 g</div>
  </div>
  <div class="item-box">
    <div class="name">Öncü Domates Salçası 830 g</div>
    <div class="price">52,50 ₺</div>
    <div class="size">830 g</div>
  </div>
  <div class="item-box">
    <div class="name">Banvit Piliç Bonfile Göğüs 500 g</div>
    <div class="price">94,00 ₺</div>
    <div class="size">500 g</div>
  </div>
</div>
"""


def _clean_price(price_str: str) -> float:
    cleaned = price_str.replace("TL", "").replace("₺", "").strip().replace(".", "").replace(",", ".")
    return float(cleaned)


def parse_migros_html(html: str) -> List[Dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    now = datetime.now(timezone.utc).isoformat()
    items: List[Dict[str, object]] = []
    for card in soup.select(".product-card"):
        name_el = card.select_one(".product-name")
        price_el = card.select_one(".product-price")
        unit_el = card.select_one(".product-unit")
        if name_el and price_el:
            items.append({
                "market": "Migros Sanal Market",
                "raw_name": name_el.get_text(strip=True),
                "price": _clean_price(price_el.get_text(strip=True)),
                "unit_size": unit_el.get_text(strip=True) if unit_el else "",
                "scraped_at": now,
            })
    return items


def parse_a101_html(html: str) -> List[Dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    now = datetime.now(timezone.utc).isoformat()
    items: List[Dict[str, object]] = []
    for box in soup.select(".item-box"):
        name_el = box.select_one(".name")
        price_el = box.select_one(".price")
        size_el = box.select_one(".size")
        if name_el and price_el:
            items.append({
                "market": "A101 Kapıda",
                "raw_name": name_el.get_text(strip=True),
                "price": _clean_price(price_el.get_text(strip=True)),
                "unit_size": size_el.get_text(strip=True) if size_el else "",
                "scraped_at": now,
            })
    return items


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


def fetch_live_market_prices(
    ingredient_names: Optional[List[str]] = None,
    page_size: int = 12,
) -> List[Dict[str, object]]:
    """
    Resmi açık veri kaynağı MarketFiyatı API (api.marketfiyati.org.tr) üzerinden
    Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi ve Hakmar canlı fiyatlarını çeker.
    Her malzeme için her marketteki en uygun canlı teklifi döndürür.
    """
    names = ingredient_names or list(LIVE_SEARCH_QUERIES.keys())
    now = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, object]] = []

    headers = {
        "User-Agent": "TarifimCepte/1.0",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=12.0, follow_redirects=True, headers=headers) as client:
        for ing_name in names:
            query = LIVE_SEARCH_QUERIES.get(ing_name, ing_name)
            try:
                resp = client.post(
                    MARKETFIYATI_SEARCH_URL,
                    json={"keywords": query, "pages": 0, "size": page_size},
                )
                if resp.status_code != 200:
                    continue
                payload = resp.json()
                content = payload.get("content") or []
            except Exception:
                continue

            # İlgisiz ürünleri (baharat harcı, cips, bebek maması, deterjan vb.) ele
            exclude_words = (
                "harc", "bulyon", "cips", "kraker", "biskuvi", "gofret", "kek ",
                "bebek", "kedi", "kopek", "sabun", "sampuan", "deterjan", "corba",
                "dondurma", "sakiz", "sekerleme", "aroma", "esans", "tozu",
            )
            ing_lower = ing_name.lower()

            # Her market için bu malzemedeki en alakalı ve makul canlı teklifleri topla
            candidates_by_market: Dict[str, List[Dict[str, object]]] = {}
            for rank_idx, prod in enumerate(content):
                title = str(prod.get("title") or "").strip()
                if not title:
                    continue
                t_low = title.lower()
                if any(ew in t_low for ew in exclude_words if ew.strip() not in ing_lower):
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
                        "scraped_at": now,
                        "_rank": rank_idx,
                    }
                    candidates_by_market.setdefault(mkt_display, []).append(cand)

            # Her markette arama alaka sırası en yüksek (ilk eşleşen) ürünü seç
            for mkt_display, cands in candidates_by_market.items():
                best = min(cands, key=lambda c: (int(c["_rank"]), float(c["price"])))
                best.pop("_rank", None)
                results.append(best)

    return results


def collect_all_market_prices(
    live_fetch: bool = False,
    ingredient_names: Optional[List[str]] = None,
) -> List[Dict[str, object]]:
    """
    Market fiyat verilerini toplar.
    - live_fetch=True: MarketFiyatı API üzerinden tüm zincir marketlerin canlı fiyatlarını çeker.
    - live_fetch=False (veya ağ erişimi yoksa): yerleşik çevrimdışı HTML yedeğini kullanır.
    """
    results: List[Dict[str, object]] = []
    if live_fetch:
        try:
            results = fetch_live_market_prices(ingredient_names=ingredient_names)
        except Exception:
            results = []

    if not results:
        results.extend(parse_migros_html(SAMPLE_MIGROS_HTML))
        results.extend(parse_a101_html(SAMPLE_A101_HTML))
    return results
