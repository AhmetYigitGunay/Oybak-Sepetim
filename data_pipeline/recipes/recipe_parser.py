"""Yunus Emre Çatakkaya — Tarif Botu ve Malzeme/Miktar/Adım Ayrıştırıcı"""
import re
from typing import Dict, List
from bs4 import BeautifulSoup

INGREDIENT_LINE_RE = re.compile(
    r"^\s*(?P<qty>\d+(?:[.,]\d+)?)\s*(?P<unit>su bardağı|çay bardağı|yemek kaşığı|tatlı kaşığı|diş|adet|kg|g|gr|ml|l)?\s*(?P<name>.+?)\s*$",
    re.IGNORECASE,
)

SAMPLE_RECIPE_HTML = """
<article class="recipe-detail">
  <h1 class="recipe-title">Zeytinyağlı Mercimekli Bulgur Pilavı</h1>
  <span class="servings">4 Kişilik</span>
  <span class="prep-time">25 dk</span>
  <ul class="ingredients">
    <li>1.5 su bardağı bulgur</li>
    <li>0.5 su bardağı kırmızı mercimek</li>
    <li>1 adet kuru soğan</li>
    <li>3 yemek kaşığı zeytinyağı</li>
  </ul>
  <ol class="steps">
    <li>Mercimeği 2 su bardağı suda diri kalacak şekilde 10 dakika haşlayın.</li>
    <li>Soğanları yemeklik doğrayıp zeytinyağında pembeleşene kadar kavurun.</li>
    <li>Bulguru, haşlanmış mercimeği ve sıcak suyu ekleyip suyunu çekene dek pişirin.</li>
  </ol>
</article>
"""


def parse_ingredient_line(line: str) -> Dict[str, object]:
    m = INGREDIENT_LINE_RE.match(line.strip())
    if not m:
        return {"quantity": 1.0, "unit": "adet", "name": line.strip()}
    qty = float(m.group("qty").replace(",", "."))
    unit = (m.group("unit") or "adet").strip().lower()
    name = m.group("name").strip()
    return {"quantity": qty, "unit": unit, "name": name}


def parse_recipe_html(html: str = SAMPLE_RECIPE_HTML) -> Dict[str, object]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one(".recipe-title").get_text(strip=True)
    serv_txt = soup.select_one(".servings").get_text(strip=True)
    prep_txt = soup.select_one(".prep-time").get_text(strip=True)

    servings = int(re.search(r"\d+", serv_txt).group(0)) if re.search(r"\d+", serv_txt) else 2
    prep_min = int(re.search(r"\d+", prep_txt).group(0)) if re.search(r"\d+", prep_txt) else 20

    ingredients: List[Dict[str, object]] = [
        parse_ingredient_line(li.get_text(" ", strip=True))
        for li in soup.select(".ingredients li")
    ]
    steps: List[Dict[str, object]] = []
    for idx, li in enumerate(soup.select(".steps li"), start=1):
        txt = li.get_text(" ", strip=True)
        min_match = re.search(r"(\d+)\s*(?:dk|dakika)", txt, re.IGNORECASE)
        timer_sec = int(min_match.group(1)) * 60 if min_match else None
        steps.append({"step_no": idx, "instruction": txt, "timer_sec": timer_sec})

    return {
        "title": title,
        "servings": servings,
        "prep_min": prep_min,
        "ingredients": ingredients,
        "steps": steps,
    }
