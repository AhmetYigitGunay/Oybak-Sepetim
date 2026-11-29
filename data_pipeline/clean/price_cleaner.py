"""Ahmet Yiğit Günay — Pandas & NumPy ile Birim Normalizasyonu ve IQR Aykırı Fiyat Temizleme"""
import re
from typing import Tuple
import numpy as np
import pandas as pd


UNIT_REGEX = re.compile(
    r"(?P<val>\d+(?:[.,]\d+)?)\s*(?P<unit>kg|kilogram|g|gr|gram|ml|mililitre|l|lt|litre|adet|li|lu|lü|lı|demet|paket)",
    re.IGNORECASE,
)


def parse_unit_size(unit_text: str, raw_name: str = "") -> Tuple[float, str]:
    """
    Ürün gramaj bilgisini ('500 g', '1.5 L', '15 adet') standart birime (kg, l, adet) çevirir.
    """
    combined = f"{unit_text} {raw_name}".strip()
    match = UNIT_REGEX.search(combined)
    if not match:
        return 1.0, "adet"

    val = float(match.group("val").replace(",", "."))
    u = match.group("unit").lower()

    if u in ("kg", "kilogram"):
        return max(val, 0.01), "kg"
    if u in ("g", "gr", "gram"):
        return max(val / 1000.0, 0.005), "kg"
    if u in ("l", "lt", "litre"):
        return max(val, 0.01), "l"
    if u in ("ml", "mililitre"):
        return max(val / 1000.0, 0.01), "l"
    return max(val, 1.0), "adet"


def clean_and_normalize_prices(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ham market ürünleri DataFrame'ini alır:
    1) Birim normalizasyonu (₺/kg, ₺/l, ₺/adet) uygular.
    2) Her malzeme grubunda IQR (Q1 - 1.5*IQR, Q3 + 1.5*IQR) ile aykırı fiyatları temizler.
    """
    if df.empty:
        return df

    out = df.copy()
    parsed = out.apply(
        lambda row: parse_unit_size(str(row.get("unit_size", "")), str(row.get("raw_name", ""))),
        axis=1,
    )
    out["std_amount"] = [p[0] for p in parsed]
    out["normalized_unit"] = [p[1] for p in parsed]
    out["normalized_unit_price"] = np.round(out["price"].astype(float) / out["std_amount"], 2)

    if "canonical_ingredient" not in out.columns:
        return out

    keep_indices = []
    for _, grp in out.groupby("canonical_ingredient"):
        if len(grp) < 4:
            keep_indices.extend(grp.index.tolist())
            continue
        q1 = np.percentile(grp["normalized_unit_price"], 25)
        q3 = np.percentile(grp["normalized_unit_price"], 75)
        iqr = max(q3 - q1, 0.01)
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        valid = grp[(grp["normalized_unit_price"] >= lower) & (grp["normalized_unit_price"] <= upper)]
        keep_indices.extend((valid if not valid.empty else grp).index.tolist())

    return out.loc[sorted(keep_indices)].reset_index(drop=True)


def compute_average_prices(cleaned_df: pd.DataFrame) -> pd.DataFrame:
    """Temizlenmiş ürünlerden malzeme bazında ortalama/min/max birim fiyat tablosu üretir."""
    if cleaned_df.empty:
        return pd.DataFrame()

    summary = (
        cleaned_df.groupby(["canonical_ingredient", "normalized_unit"], as_index=False)
        .agg(
            avg_unit_price=("normalized_unit_price", lambda s: round(float(np.mean(s)), 2)),
            min_unit_price=("normalized_unit_price", lambda s: round(float(np.min(s)), 2)),
            max_unit_price=("normalized_unit_price", lambda s: round(float(np.max(s)), 2)),
            sample_count=("normalized_unit_price", "count"),
        )
    )
    return summary
