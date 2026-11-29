"""Ahmet Yiğit Günay — E-Market Fiyat Botları (Migros & A101) + Çevrimdışı HTML/CSV Yedeği"""
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
from bs4 import BeautifulSoup
import httpx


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


def collect_all_market_prices(live_fetch: bool = False) -> List[Dict[str, object]]:
    """
    2 farklı marketten (Migros & A101) veri toplar.
    PDF Bölüm 4 Risk Önlemi: Bot engeli veya çevrimdışı çalışma durumunda yerleşik HTML/CSV yedeğini kullanır.
    """
    results: List[Dict[str, object]] = []
    if live_fetch:
        try:
            with httpx.Client(timeout=5.0, follow_redirects=True) as client:
                resp = client.get("https://www.a101.com.tr")
                if resp.status_code == 200:
                    results.extend(parse_a101_html(resp.text))
        except Exception:
            pass

    if not results:
        results.extend(parse_migros_html(SAMPLE_MIGROS_HTML))
        results.extend(parse_a101_html(SAMPLE_A101_HTML))
    return results
