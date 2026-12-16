"""HuggingFace 104bit/turkish-recipe-dataset yükleyici ve normalleştirici."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

import httpx

DATASET_REPO = "104bit/turkish-recipe-dataset"
DATASET_URL = (
    "https://huggingface.co/datasets/104bit/turkish-recipe-dataset/"
    "resolve/main/recipes_groq_cleaned.json"
)
DATA_DIR = Path(__file__).resolve().parent
LOCAL_DATASET_PATH = DATA_DIR / "turkish_recipe_dataset.json"

_TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def normalize_tr(text: str) -> str:
    return (text or "").translate(_TR_MAP).lower().strip()


def map_to_app_category(raw_category: str, title: str = "") -> str:
    """HuggingFace kategorisini TarifimCepte kanonik kategorilerine eşler."""
    cat = normalize_tr(raw_category)
    t = normalize_tr(title)

    if any(k in t for k in ("makarna", "spagetti", "penne", "fettuccine", "eriste", "pilav", "bulgur pilavi", "risotto", "noodle", "manti")):
        if cat in ("ana yemek", "atistirmalik", "kahvalti", ""):
            return "Makarna & Pilav"

    if cat == "corba":
        return "Çorba"
    if cat == "tatli":
        return "Tatlı"
    if cat in ("salata", "tursu"):
        return "Salata & Meze"
    if cat == "kahvalti":
        return "Kahvaltı & Pratik"
    if cat in ("atistirmalik", "icecek"):
        return "Atıştırmalık"
    return "Ana Yemek"


def estimate_total_time_min(rec: Dict[str, Any]) -> int:
    prep = rec.get("hazirlik_suresi_dk")
    cook = rec.get("pisirme_suresi_dk")
    total = 0
    if isinstance(prep, (int, float)) and prep > 0:
        total += int(prep)
    if isinstance(cook, (int, float)) and cook > 0:
        total += int(cook)
    if total <= 0:
        diff = normalize_tr(str(rec.get("zorluk") or ""))
        if diff == "kolay":
            return 20
        if diff == "zor":
            return 60
        return 35
    return max(5, min(180, total))


def extract_ingredient_names(rec: Dict[str, Any]) -> List[str]:
    ings = rec.get("malzemeler") or []
    names: List[str] = []
    for item in ings:
        if isinstance(item, dict):
            name = str(item.get("isim") or "").strip()
            if name:
                names.append(name)
        elif isinstance(item, str) and item.strip():
            names.append(item.strip())
    return names


def extract_steps(rec: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_steps = rec.get("yapilis_adimlari") or []
    steps: List[Dict[str, Any]] = []
    for idx, s in enumerate(raw_steps, start=1):
        txt = str(s).strip()
        if not txt:
            continue
        min_match = re.search(r"(\d+)\s*(?:dk|dakika)", txt, re.IGNORECASE)
        timer_sec = int(min_match.group(1)) * 60 if min_match else None
        steps.append({"step_no": idx, "instruction": txt, "timer_sec": timer_sec})
    return steps


def load_hf_turkish_recipes(path: Path = LOCAL_DATASET_PATH) -> List[Dict[str, Any]]:
    """Yerel önbellekten (yoksa HuggingFace'ten indirerek) 3.320 Türkçe tarifi yükler."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        resp = httpx.get(DATASET_URL, follow_redirects=True, timeout=90)
        resp.raise_for_status()
        path.write_bytes(resp.content)

    raw_data = json.loads(path.read_text(encoding="utf-8"))
    cleaned: List[Dict[str, Any]] = []
    for idx, rec in enumerate(raw_data, start=1):
        title = str(rec.get("tarif_adi") or "").strip()
        if not title:
            continue
        ing_names = extract_ingredient_names(rec)
        steps = extract_steps(rec)
        if not ing_names or not steps:
            continue

        raw_cat = str(rec.get("kategori") or "ana yemek").strip()
        app_cat = map_to_app_category(raw_cat, title)
        total_min = estimate_total_time_min(rec)
        diff = normalize_tr(str(rec.get("zorluk") or "orta")) or "orta"
        methods = rec.get("pisirme_yontemi") or []
        if isinstance(methods, str):
            methods = [methods]
        methods_clean = [normalize_tr(str(m)) for m in methods if str(m).strip()]

        cleaned.append({
            "id": idx,
            "title": title,
            "raw_category": raw_cat,
            "category": app_cat,
            "prep_min": total_min,
            "difficulty": diff,
            "cooking_methods": methods_clean,
            "ingredients": ing_names,
            "raw_ingredients": rec.get("malzemeler") or [],
            "steps": steps,
        })
    return cleaned
