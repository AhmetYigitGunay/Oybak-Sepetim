"""Ahmet Yiğit Günay — RapidFuzz ile Market Ürün Adı -> Standart Malzeme Bulanık Eşleştirme"""
import json
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz, process

STOP_BRANDS = {
    "migros", "birsah", "yoremce", "carrefour", "pinar", "sutas", "icim", "tat", "filiz",
    "oba", "banvit", "dardanel", "ulker", "eti", "komili", "taris", "keskinoglu", "oncu",
    "tam", "yagli", "yarim", "dogal", "organik", "taze", "yerli", "paket", "ekonomik",
}

TR_MAP = str.maketrans("çÇğĞıIİöÖşŞüÜ", "ccggiiioossuu")


def normalize_product_text(raw_name: str) -> str:
    txt = (raw_name or "").translate(TR_MAP).lower()
    txt = re.sub(r"\b\d+(?:[.,]\d+)?\s*(kg|g|gr|ml|l|lt|adet|li|lu)\b", " ", txt)
    txt = re.sub(r"[^a-z0-9\s]", " ", txt)
    tokens = [t for t in txt.split() if t not in STOP_BRANDS and len(t) > 1]
    return " ".join(tokens)


class IngredientFuzzyMatcher:
    """Elle düzeltme sözlüğü (manual_overrides.json) + RapidFuzz token_set_ratio eşleştiricisi."""

    def __init__(self, canonical_ingredients: List[str], overrides_path: Optional[Path] = None):
        self.canonical_ingredients = canonical_ingredients
        if overrides_path is None:
            overrides_path = Path(__file__).resolve().parent / "manual_overrides.json"
        self.overrides: Dict[str, str] = {}
        if overrides_path.exists():
            raw_map = json.loads(overrides_path.read_text(encoding="utf-8"))
            self.overrides = {k.translate(TR_MAP).lower().strip(): v for k, v in raw_map.items()}

    def match(self, raw_product_name: str, threshold: float = 68.0) -> Tuple[Optional[str], float]:
        full_key = (raw_product_name or "").translate(TR_MAP).lower().strip()
        if full_key in self.overrides:
            return self.overrides[full_key], 1.0

        cleaned = normalize_product_text(raw_product_name)
        if not cleaned or not self.canonical_ingredients:
            return None, 0.0

        # Önce tam alt-dize kontrolü
        for canon in sorted(self.canonical_ingredients, key=len, reverse=True):
            if canon in cleaned.split() or f" {canon} " in f" {cleaned} ":
                return canon, 0.97

        best = process.extractOne(cleaned, self.canonical_ingredients, scorer=fuzz.token_set_ratio)
        if best is None:
            return None, 0.0
        matched_canon, score, _ = best
        if score < threshold:
            return None, round(score / 100.0, 2)
        return matched_canon, round(score / 100.0, 2)
