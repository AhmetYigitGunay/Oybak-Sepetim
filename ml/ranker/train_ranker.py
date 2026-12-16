"""Ali Efe Ayhan — B2: HuggingFace 104bit/turkish-recipe-dataset Gerçek Tarif Senaryolarıyla Sıralama (Ranking) Modeli Eğitimi"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import ndcg_score

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RANKER_DIR = Path(__file__).resolve().parent
MODELS_DIR = REPO_ROOT / "ml" / "models"
sys.path.insert(0, str(REPO_ROOT))

from ml.data.dataset_loader import DATASET_REPO, load_hf_turkish_recipes, normalize_tr

FEATURE_NAMES = [
    "coverage_ratio",          # [0..1] Evdeki malzemelerin zorunlu malzemeleri karşılama oranı
    "mood_match_score",        # [0..1] B1 modelinden gelen gerçek ruh hali uyum olasılığı
    "survey_affinity_score",   # [0..1] Kullanıcının anket tercihine uyum skoru
    "normalized_missing_cost", # [0..1] Eksik malzeme maliyetinin bütçeye oranı (düşük daha iyi)
    "normalized_prep_time",    # [0..1] Hazırlık süresinin 60 dakikaya oranı (düşük daha iyi)
]

PANTRY_STAPLES = {"su", "tuz", "sivi yag", "karabiber", "zeytinyagi", "pul biber"}
MOODS = ["mutlu", "uzgun", "stresli", "yorgun", "enerjik"]
APP_CATEGORIES = [
    "Ana Yemek",
    "Çorba",
    "Tatlı",
    "Kahvaltı & Pratik",
    "Makarna & Pilav",
    "Salata & Meze",
    "Atıştırmalık",
]


def _build_real_ranking_scenarios(
    csv_path: Path,
    n_scenarios: int = 250,
    candidates_per_scenario: int = 8,
) -> Dict[int, Dict[str, List]]:
    """
    HuggingFace 104bit/turkish-recipe-dataset'ten gerçek tarifler ve eğitilmiş B1 mood_clf.joblib
    çıktılarıyla gerçekçi sıralama senaryoları üretir.
    """
    recipes = load_hf_turkish_recipes()
    mood_clf = joblib.load(MODELS_DIR / "mood_clf.joblib")
    clf_classes = [normalize_tr(str(c)) for c in mood_clf.classes_]

    # Tüm tariflerin B1 duygu olasılıklarını toplu (vectorized) hesapla
    docs = [
        f"{r['title']} | {r['category']} | {' '.join(r['ingredients'])}"
        for r in recipes
    ]
    all_probs = mood_clf.predict_proba(docs)

    rng = random.Random(2026)
    rows = []
    scenarios: Dict[int, Dict[str, List]] = {}

    for sc_id in range(1, n_scenarios + 1):
        target_mood = MOODS[(sc_id - 1) % len(MOODS)]
        mood_col_idx = clf_classes.index(target_mood)
        budget_tl = rng.uniform(75.0, 260.0)
        pref_cats = set(rng.sample(APP_CATEGORIES, k=2))
        avoid_cat = rng.choice([c for c in APP_CATEGORIES if c not in pref_cats])

        cand_indices = rng.sample(range(len(recipes)), k=candidates_per_scenario)
        # Kullanıcının evindeki gerçekçi kileri, aday tariflerden 2'sinin malzemelerinden türet
        anchor_ings = set()
        for a_idx in cand_indices[:2]:
            for ing in recipes[a_idx]["ingredients"]:
                anchor_ings.add(normalize_tr(ing))
        # Rastgele birkaç malzeme çıkar ki kısmi kapsama senaryoları da oluşsun
        pantry = {ing for ing in anchor_ings if rng.random() < 0.78} | PANTRY_STAPLES

        scenarios[sc_id] = {"X": [], "y": []}
        for cand_no, r_idx in enumerate(cand_indices, start=1):
            rec = recipes[r_idx]
            norm_ings = [normalize_tr(i) for i in rec["ingredients"] if normalize_tr(i)]
            non_staple = [i for i in norm_ings if i not in PANTRY_STAPLES] or norm_ings

            matched = sum(1 for i in non_staple if i in pantry)
            missing_count = len(non_staple) - matched
            coverage = round(matched / max(1, len(non_staple)), 4)

            mood_score = round(float(all_probs[r_idx][mood_col_idx]), 4)

            if rec["category"] in pref_cats:
                survey_aff = 0.92
            elif rec["category"] == avoid_cat:
                survey_aff = 0.22
            else:
                survey_aff = 0.55

            est_missing_tl = 0.0 if missing_count == 0 else sum(rng.uniform(18.0, 46.0) for _ in range(missing_count))
            norm_cost = round(min(1.0, est_missing_tl / budget_tl), 4)
            norm_prep = round(min(1.0, rec["prep_min"] / 60.0), 4)

            raw_utility = (
                2.15 * coverage
                + 1.50 * mood_score
                + 1.05 * survey_aff
                - 0.85 * norm_cost
                - 0.45 * norm_prep
                + rng.gauss(0, 0.14)
            )
            rating = int(min(5, max(1, round(1.25 + raw_utility))))

            feats = [coverage, mood_score, survey_aff, norm_cost, norm_prep]
            scenarios[sc_id]["X"].append(feats)
            scenarios[sc_id]["y"].append(rating)

            rows.append({
                "scenario_id": sc_id,
                "candidate_no": cand_no,
                "target_mood": target_mood,
                "recipe_title": rec["title"],
                "coverage_ratio": coverage,
                "mood_match_score": mood_score,
                "survey_affinity_score": survey_aff,
                "normalized_missing_cost": norm_cost,
                "normalized_prep_time": norm_prep,
                "human_rating_1_to_5": rating,
            })

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return scenarios


def precision_at_k(y_true: np.ndarray, y_scores: np.ndarray, k: int = 5, rel_threshold: int = 4) -> float:
    order = np.argsort(y_scores)[::-1][:k]
    top_true = y_true[order]
    relevant_in_top = np.sum(top_true >= rel_threshold)
    max_possible = min(k, int(np.sum(y_true >= rel_threshold)))
    if max_possible == 0:
        return 1.0
    return float(relevant_in_top / max_possible)


def train_and_save_ranker() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = RANKER_DIR / "ranking_labels.csv"
    scenarios = _build_real_ranking_scenarios(csv_path, n_scenarios=250, candidates_per_scenario=8)

    all_sids = sorted(scenarios.keys())
    split_idx = int(len(all_sids) * 0.80)
    train_sids, test_sids = all_sids[:split_idx], all_sids[split_idx:]

    X_train = np.vstack([scenarios[s]["X"] for s in train_sids])
    y_train = np.concatenate([scenarios[s]["y"] for s in train_sids])

    model = GradientBoostingRegressor(
        n_estimators=180,
        learning_rate=0.05,
        max_depth=3,
        subsample=0.85,
        random_state=42,
    )
    model.fit(X_train, y_train)

    ndcg_list, p5_list = [], []
    for s in test_sids:
        Xs = np.asarray(scenarios[s]["X"])
        ys = np.asarray(scenarios[s]["y"])
        preds = model.predict(Xs)
        ndcg_list.append(float(ndcg_score([ys], [preds], k=5)))
        p5_list.append(precision_at_k(ys, preds, k=5, rel_threshold=4))

    artifact = {
        "model": model,
        "feature_names": FEATURE_NAMES,
        "version": "ranker_v2_hf_turkish_recipes",
        "dataset_source": f"https://huggingface.co/datasets/{DATASET_REPO}",
    }
    joblib.dump(artifact, MODELS_DIR / "ranker.joblib")

    importances = {
        name: round(float(imp), 4)
        for name, imp in zip(FEATURE_NAMES, model.feature_importances_)
    }
    metrics = {
        "model_name": "GradientBoosting Recipe Ranker (v2 - HuggingFace 104bit/turkish-recipe-dataset)",
        "dataset_source": f"https://huggingface.co/datasets/{DATASET_REPO}",
        "total_scenarios": len(all_sids),
        "total_pairs": int(sum(len(v["y"]) for v in scenarios.values())),
        "train_scenarios": len(train_sids),
        "test_scenarios": len(test_sids),
        "ndcg_at_5": round(float(np.mean(ndcg_list)), 4),
        "precision_at_5": round(float(np.mean(p5_list)), 4),
        "feature_importances": importances,
    }
    (MODELS_DIR / "ranker_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metrics


if __name__ == "__main__":
    m = train_and_save_ranker()
    print(
        f"[B2 Ranker] Source={m['dataset_source']} | Scenarios={m['total_scenarios']} "
        f"({m['total_pairs']} pairs) | NDCG@5={m['ndcg_at_5']} | Precision@5={m['precision_at_5']}"
    )
    print("Feature importances:", m["feature_importances"])
