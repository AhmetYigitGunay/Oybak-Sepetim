"""Ali Efe Ayhan — B) Duygu Sınıflandırıcı ve Sıralama (Ranking) Modeli Çıkarım Modülü"""
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import joblib
import numpy as np

from app.ai.rules import FilteredCandidate
from app.config import settings
from app.models.recipe import Recipe
from app.models.user import SurveyAnswer
from app.services.budget import canonicalize_tr


MOOD_DISPLAY_LABELS = {
    "mutlu": "Mutlu",
    "uzgun": "Üzgün",
    "stresli": "Stresli",
    "yorgun": "Yorgun",
    "enerjik": "Enerjik",
}


class RecipeRecommendationRanker:
    """Açılışta mood_clf.joblib ve ranker.joblib dosyalarını yükler; aday tarifleri puanlar."""

    def __init__(self) -> None:
        self.mood_clf = None
        self.ranker_model = None
        self.loaded = False

    def load_models(self) -> None:
        mood_path = Path(settings.mood_model_path)
        ranker_path = Path(settings.ranker_model_path)

        if mood_path.exists():
            try:
                self.mood_clf = joblib.load(mood_path)
            except Exception:
                self.mood_clf = None

        if ranker_path.exists():
            try:
                artifact = joblib.load(ranker_path)
                self.ranker_model = artifact["model"] if isinstance(artifact, dict) else artifact
            except Exception:
                self.ranker_model = None

        self.loaded = True

    def compute_mood_score(self, recipe: Recipe, target_mood: str) -> float:
        canon_mood = canonicalize_tr(target_mood) or "mutlu"
        tag_scores = [
            t.score for t in (recipe.mood_tags or []) if canonicalize_tr(t.mood) == canon_mood
        ]
        db_score = float(tag_scores[0]) if tag_scores else None

        clf_score = None
        if self.mood_clf is not None:
            ing_text = " ".join(ri.ingredient.name for ri in recipe.recipe_ingredients if ri.ingredient)
            doc = f"{recipe.title} | {recipe.category} | {ing_text}"
            try:
                probs = self.mood_clf.predict_proba([doc])[0]
                classes = [canonicalize_tr(str(c)) for c in self.mood_clf.classes_]
                if canon_mood in classes:
                    clf_score = float(probs[classes.index(canon_mood)])
            except Exception:
                clf_score = None

        if db_score is not None and clf_score is not None:
            return round(0.65 * db_score + 0.35 * clf_score, 4)
        if db_score is not None:
            return round(db_score, 4)
        if clf_score is not None:
            return round(clf_score, 4)
        return 0.60

    @staticmethod
    def _recipe_matches_preference(recipe: Recipe, pref: str) -> bool:
        """Çeşitlendirilmiş anket kategori etiketlerini (ve eski kategori adlarını) tarifle eşler."""
        if recipe.category == pref:
            return True
        p = canonicalize_tr(pref)
        cat = canonicalize_tr(recipe.category)
        title = canonicalize_tr(recipe.title)
        ings = " ".join(
            canonicalize_tr(ri.ingredient.name)
            for ri in (recipe.recipe_ingredients or [])
            if ri.ingredient
        )
        text = f"{title} {ings}"

        if "corba" in p:
            return cat == "corba"
        if "tatli" in p or "pasta" in p:
            return cat == "tatli"
        if "makarna" in p or "pilav" in p:
            return cat == "makarna & pilav" or "makarna" in title or "pilav" in title
        if "salata" in p or "meze" in p or "kase" in p:
            return cat == "salata & meze" or "salata" in title or "kase" in title
        if "kahvalti" in p:
            return cat == "kahvalti & pratik" or "omlet" in title or "menemen" in title
        if "15 dakikada" in p or "tek tava" in p:
            return recipe.prep_min <= 20 or cat == "kahvalti & pratik"
        if "atistirmalik" in p or "borek" in p or "hamur" in p:
            return cat == "atistirmalik" or any(k in title for k in ("tost", "borek", "kurabiye", "pide", "patates"))
        if "sebze" in p or "zeytinyagli" in p:
            return any(k in text for k in ("ispanak", "patlican", "kabak", "havuc", "domates", "biber", "nohut", "mercimek"))
        if "firin" in p or "izgara" in p:
            return any(k in title for k in ("firin", "izgara", "kofte", "karniyarik", "pide", "tavuk"))
        if "protein" in p or "fit" in p:
            return any(k in text for k in ("tavuk", "yumurta", "ton baligi", "ispanak", "nohut", "mercimek", "yulaf"))
        if "ana yemek" in p or "ev yemek" in p:
            return cat == "ana yemek"
        return False

    @classmethod
    def compute_survey_affinity(cls, recipe: Recipe, survey_answers: List[SurveyAnswer], target_mood: str) -> float:
        if not survey_answers:
            return 0.55

        canon_mood = canonicalize_tr(target_mood)
        score = 0.50

        for ans in survey_answers:
            ans_mood = canonicalize_tr(ans.mood)
            data: Dict = ans.answer_json or {}
            prefs = data.get("preferred_categories", [])
            avoids = data.get("avoid_categories", [])

            matched_pref = any(cls._recipe_matches_preference(recipe, p) for p in prefs)
            matched_avoid = any(cls._recipe_matches_preference(recipe, a) for a in avoids)

            if ans_mood == canon_mood:
                if matched_pref:
                    score += 0.45
                elif prefs:
                    # Kullanıcı bu ruh hali için belirli kategoriler seçtiyse seçilmeyenleri geri plana al
                    score -= 0.25
                if matched_avoid:
                    score -= 0.45
            else:
                if matched_pref:
                    score += 0.08
                if matched_avoid:
                    score -= 0.12

        return round(min(1.0, max(0.05, score)), 4)

    def rank_candidates(
        self,
        candidates: List[FilteredCandidate],
        target_mood: str,
        survey_answers: List[SurveyAnswer],
        budget_tl: Optional[float] = None,
        top_k: int = 5,
    ) -> List[Tuple[FilteredCandidate, float, float, float, str]]:
        """
        Her aday için (candidate, rank_score, mood_score, survey_score, explanation) döner.
        """
        if not self.loaded:
            self.load_models()

        if not candidates:
            return []

        feature_rows = []
        meta_rows = []
        denom_budget = max(budget_tl or 150.0, 25.0)
        canon_mood = canonicalize_tr(target_mood) or "mutlu"

        # Tek seferde toplu (vectorized) ML duygu tahmini (döngü içi predict_proba yerine)
        batch_clf_scores: List[Optional[float]] = [None] * len(candidates)
        if self.mood_clf is not None:
            try:
                classes = [canonicalize_tr(str(c)) for c in self.mood_clf.classes_]
                if canon_mood in classes:
                    mood_idx = classes.index(canon_mood)
                    docs = [
                        f"{c.recipe.title} | {c.recipe.category} | "
                        + " ".join(ri.ingredient.name for ri in c.recipe.recipe_ingredients if ri.ingredient)
                        for c in candidates
                    ]
                    probs_matrix = self.mood_clf.predict_proba(docs)
                    batch_clf_scores = [float(row[mood_idx]) for row in probs_matrix]
            except Exception:
                batch_clf_scores = [None] * len(candidates)

        for cand, clf_s in zip(candidates, batch_clf_scores):
            tag_scores = [
                t.score for t in (cand.recipe.mood_tags or []) if canonicalize_tr(t.mood) == canon_mood
            ]
            db_s = float(tag_scores[0]) if tag_scores else None
            if db_s is not None and clf_s is not None:
                mood_s = round(0.65 * db_s + 0.35 * clf_s, 4)
            elif db_s is not None:
                mood_s = round(db_s, 4)
            elif clf_s is not None:
                mood_s = round(clf_s, 4)
            else:
                mood_s = 0.60

            survey_s = self.compute_survey_affinity(cand.recipe, survey_answers, target_mood)
            norm_cost = min(1.0, cand.estimated_missing_cost_tl / denom_budget)
            norm_prep = min(1.0, cand.recipe.prep_min / 60.0)

            feature_rows.append([
                cand.coverage_ratio,
                mood_s,
                survey_s,
                norm_cost,
                norm_prep,
            ])
            meta_rows.append((cand, mood_s, survey_s, norm_cost, norm_prep))

        X = np.asarray(feature_rows, dtype=float)
        if self.ranker_model is not None:
            raw_preds = self.ranker_model.predict(X)
            # 1..5 aralığındaki tahmini 0..100 puanına ölçekle + anket tercihine güçlü öncelik ver
            scaled_scores = [
                round(
                    min(99.5, max(10.0, float(p) * 18.0 + (meta[2] - 0.5) * 18.0)),
                    1,
                )
                for p, meta in zip(raw_preds, meta_rows)
            ]
        else:
            # Ağırlıklı soğuk başlangıç skoru (PDF Bölüm 3.2-B2)
            scaled_scores = [
                round(
                    100.0 * (
                        0.40 * row[0]
                        + 0.28 * row[1]
                        + 0.18 * row[2]
                        + 0.08 * (1.0 - row[3])
                        + 0.06 * (1.0 - row[4])
                    ),
                    1,
                )
                for row in feature_rows
            ]

        enriched = []
        mood_tr = MOOD_DISPLAY_LABELS.get(canonicalize_tr(target_mood), target_mood.capitalize())
        for (cand, mood_s, survey_s, _, _), rank_s in zip(meta_rows, scaled_scores):
            reasons = []
            if len(cand.missing_ingredients) == 0:
                reasons.append("Evdeki malzemelerinizle eksiksiz yapılabilir")
            else:
                reasons.append(
                    f"Sadece {len(cand.missing_ingredients)} ek malzeme (~{cand.estimated_missing_cost_tl:.2f} ₺)"
                )
            reasons.append(f"'{mood_tr}' ruh halinize %{int(round(mood_s * 100))} uyumlu")
            if survey_s >= 0.70:
                reasons.append(f"Ankette sevdiğiniz '{cand.recipe.category}' kategorisinde")
            reasons.append(f"{cand.recipe.prep_min} dk hazırlık")

            explanation = " • ".join(reasons)
            enriched.append((cand, rank_s, mood_s, survey_s, explanation))

        enriched.sort(key=lambda item: item[1], reverse=True)
        return enriched[:top_k]


ranker_engine = RecipeRecommendationRanker()
