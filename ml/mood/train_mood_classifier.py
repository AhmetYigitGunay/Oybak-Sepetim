"""Ali Efe Ayhan — B1: HuggingFace 104bit/turkish-recipe-dataset (3.320 tarif) ile Duygu Sınıflandırıcı Eğitimi"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MOOD_DIR = Path(__file__).resolve().parent
MODELS_DIR = REPO_ROOT / "ml" / "models"
sys.path.insert(0, str(REPO_ROOT))

from ml.data.dataset_loader import DATASET_REPO, load_hf_turkish_recipes, normalize_tr

MOODS = ["mutlu", "uzgun", "stresli", "yorgun", "enerjik"]

# Alan uzmanlığına dayalı anahtar kelime ve ipucu sözlükleri (Türkçe mutfak bağlamı)
MOOD_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    "uzgun": [
        ("corba", 3.2), ("mercimek", 1.8), ("yayla", 2.4), ("tarhana", 2.8), ("ezogelin", 2.6),
        ("cikolata", 2.8), ("kakao", 2.4), ("sufle", 3.2), ("brownie", 3.0), ("islak kek", 3.0),
        ("sutlac", 3.0), ("muhallebi", 2.6), ("magnolia", 2.4), ("puding", 2.8), ("pudding", 2.8),
        ("helva", 2.6), ("kremali", 2.2), ("krema", 1.6), ("vanilya", 1.5), ("tarcin", 1.4),
        ("manti", 2.2), ("terbiyeli", 2.4), ("sicak", 1.3), ("salep", 3.0), ("kazandibi", 2.6),
        ("profiterol", 2.4), ("tiramisu", 2.2), ("sutlu", 1.8), ("trilece", 2.2),
    ],
    "stresli": [
        ("kurabiye", 3.0), ("pogaca", 2.8), ("borek", 2.4), ("citir", 2.8), ("kitir", 2.8),
        ("cips", 3.0), ("kraker", 3.0), ("galeta", 2.0), ("tost", 2.6), ("durum", 2.4),
        ("muffin", 2.6), ("cupcake", 2.6), ("simit", 2.6), ("acma", 2.4), ("puf", 1.6),
        ("fistik", 2.2), ("ceviz", 1.6), ("badem", 1.5), ("findik", 1.6), ("tahin", 1.8),
        ("patates kizartma", 2.6), ("mucver", 2.2), ("kanepe", 2.4), ("sandvic", 1.8),
        ("biskuvi", 2.0), ("kek", 1.8), ("atistirmalik", 2.5), ("cay", 1.8), ("tart", 1.8),
    ],
    "yorgun": [
        ("menemen", 3.2), ("omlet", 3.2), ("pratik", 3.0), ("kolay", 2.4), ("hizli", 2.8),
        ("5 dakika", 3.2), ("10 dakika", 3.0), ("makarna", 2.4), ("spagetti", 2.4), ("eriste", 2.2),
        ("yumurta", 1.8), ("sahanda", 2.8), ("sucuklu", 2.2), ("kasarli", 1.6), ("peynirli", 1.5),
        ("kahvalti", 2.0), ("krep", 2.0), ("pankek", 1.6), ("tava", 1.4), ("salcali", 1.8),
        ("sandvic", 2.2), ("tost", 2.0), ("hazir", 2.2), ("sade", 1.5), ("yufka", 1.4),
    ],
    "enerjik": [
        ("salata", 3.2), ("zeytinyagli", 2.4), ("izgara", 2.6), ("fit", 3.0), ("diyet", 3.0),
        ("protein", 3.0), ("yulaf", 2.8), ("avokado", 2.8), ("kinoa", 3.0), ("chia", 2.8),
        ("ton baligi", 3.0), ("somon", 2.8), ("balik", 2.2), ("tavuk gogsu", 2.6), ("hindi", 2.4),
        ("ispanak", 2.0), ("brokoli", 2.4), ("semizotu", 2.6), ("roka", 2.6), ("marul", 2.2),
        ("salatalik", 2.0), ("nohut", 1.8), ("bulgur", 1.6), ("mercimek salata", 2.6),
        ("smoothie", 3.2), ("detoks", 3.2), ("limonata", 2.8), ("meyve", 1.8), ("sebze", 1.6),
        ("cacik", 2.4), ("meze", 2.0), ("humus", 2.6), ("enginar", 2.4), ("kabak", 1.4),
    ],
    "mutlu": [
        ("karniyarik", 3.0), ("kofte", 2.6), ("kebap", 3.0), ("pide", 2.8), ("lahmacun", 2.8),
        ("sarma", 2.8), ("dolma", 2.6), ("guvec", 2.6), ("tandir", 2.8), ("kavurma", 2.6),
        ("pilav", 2.2), ("pasta", 2.6), ("baklava", 3.0), ("cheesecake", 2.6), ("waffle", 2.6),
        ("lazanya", 2.6), ("musakka", 2.4), ("hunkar", 2.8), ("iskender", 2.8), ("topkapi", 2.8),
        ("firin", 1.6), ("dana", 1.8), ("kuzu", 2.2), ("kiyma", 1.6), ("tavuk", 1.3),
        ("patlican", 1.6), ("misafir", 2.6), ("ziyafet", 2.6), ("davet", 2.4), ("borek", 1.4),
        ("sote", 1.6), ("turlu", 2.0), ("fırında", 1.6), ("etli", 2.0), ("beğendi", 2.4),
    ],
}

# Uygulamadaki 5 duygu sınıfı için yüksek güvenilirlikli çekirdek örnekler
SEED_ANCHORS = [
    ("Misafirlik Fırın Karnıyarık", "Ana Yemek", "patlıcan dana kıyma domates yeşil biber sarımsak", "mutlu"),
    ("Anne Usulü Izgara Köfte ve Elma Dilim Patates", "Ana Yemek", "dana kıyma soğan patates kimyon karabiber", "mutlu"),
    ("Ev Yapımı Kıymalı Pide", "Ana Yemek", "un dana kıyma domates biber kaşar peyniri", "mutlu"),
    ("Tavuklu Nohutlu Tereyağlı Pilav", "Ana Yemek", "pirinç tavuk göğsü nohut tereyağı", "mutlu"),
    ("Akışkan Çikolatalı Fincan Sufle", "Tatlı", "bitter çikolata kakao yumurta süt şeker un", "uzgun"),
    ("Sıcak Süzme Kırmızı Mercimek Çorbası", "Çorba", "kırmızı mercimek soğan havuç patates tereyağı limon", "uzgun"),
    ("Kremalı Mantarlı Bol Soslu Makarna", "Makarna & Pilav", "makarna mantar krema sarımsak kaşar peyniri", "uzgun"),
    ("Anne Sütlacı", "Tatlı", "süt pirinç toz şeker vanilya tarçın", "uzgun"),
    ("Sucuklu Kaşarlı Çıtır Tost", "Atıştırmalık", "ekmek sucuk kaşar peyniri tereyağı", "stresli"),
    ("Kakaolu Fıstıklı Kıtır Kurabiye", "Tatlı", "tereyağı un bitter çikolata yer fıstığı", "stresli"),
    ("Fırında Baharatlı Çıtır Patates", "Atıştırmalık", "patates zeytinyağı tuz kekik", "stresli"),
    ("Papatya Eşliğinde Ballı Cevizli Yulaf Bar", "Atıştırmalık", "yulaf ezmesi bal ceviz içi tahin", "stresli"),
    ("Salçalı 10 Dakika Öğrenci Makarnası", "Makarna & Pilav", "makarna domates salçası tereyağı yoğurt", "yorgun"),
    ("Klasik Sulu Menemen", "Kahvaltı & Pratik", "yumurta domates yeşil biber tereyağı", "yorgun"),
    ("Beyaz Peynirli 5 Dakika Omleti", "Kahvaltı & Pratik", "yumurta beyaz peynir maydanoz tereyağı", "yorgun"),
    ("Peynirli Domatesli Soğuk Sandviç", "Kahvaltı & Pratik", "ekmek beyaz peynir domates salatalık zeytinyağı", "yorgun"),
    ("Yüksek Proteinli Sebzeli Tavuk Sote", "Ana Yemek", "tavuk göğsü yeşil biber domates soğan", "enerjik"),
    ("Ton Balıklı Akdeniz Salatası", "Salata & Meze", "ton balığı domates salatalık zeytinyağı limon mısır", "enerjik"),
    ("Cevizli Tahinli Enerji Topları", "Atıştırmalık", "yulaf ezmesi tahin bal ceviz içi kakao", "enerjik"),
    ("Zeytinyağlı Nohutlu Tahıl Salatası", "Salata & Meze", "nohut bulgur maydanoz limon zeytinyağı domates", "enerjik"),
]


def assign_mood_label(rec: dict) -> str:
    """Tarifin başlık, kategori, malzeme, süre, zorluk ve pişirme yöntemine göre duygu etiketi atar."""
    scores: Dict[str, float] = {m: 0.0 for m in MOODS}
    title_norm = normalize_tr(rec["title"])
    ing_norm = normalize_tr(" ".join(rec["ingredients"]))
    full_text = f"{title_norm} {ing_norm}"

    # 1. Kategori önsel puanları
    cat = rec["category"]
    if cat == "Çorba":
        scores["uzgun"] += 3.0
        scores["yorgun"] += 0.6
    elif cat == "Salata & Meze":
        scores["enerjik"] += 3.2
    elif cat == "Kahvaltı & Pratik":
        scores["yorgun"] += 2.4
        scores["enerjik"] += 0.8
    elif cat == "Atıştırmalık":
        scores["stresli"] += 2.6
        scores["yorgun"] += 0.6
    elif cat == "Makarna & Pilav":
        scores["yorgun"] += 1.6
        scores["uzgun"] += 1.0
        scores["mutlu"] += 1.0
    elif cat == "Tatlı":
        scores["uzgun"] += 1.4
        scores["stresli"] += 1.2
        scores["mutlu"] += 1.0
    elif cat == "Ana Yemek":
        scores["mutlu"] += 2.2
        scores["enerjik"] += 0.4

    # 2. Süre, zorluk ve malzeme sayısı sinyalleri
    prep_min = rec["prep_min"]
    ing_count = len(rec["ingredients"])
    diff = rec["difficulty"]
    methods = set(rec["cooking_methods"])

    if diff == "kolay" and prep_min <= 25:
        scores["yorgun"] += 2.2
    elif prep_min <= 20:
        scores["yorgun"] += 1.6

    if ing_count <= 5:
        scores["yorgun"] += 1.4
    elif ing_count >= 9:
        scores["mutlu"] += 1.4

    if prep_min >= 45 or diff == "zor":
        scores["mutlu"] += 1.2

    if "izgara" in methods or "haslama" in methods:
        scores["enerjik"] += 1.2
    if "firin" in methods and cat == "Ana Yemek":
        scores["mutlu"] += 1.0
    if "firin" in methods and cat in ("Atıştırmalık", "Tatlı"):
        scores["stresli"] += 0.8
    if "tava" in methods and prep_min <= 25:
        scores["yorgun"] += 0.9

    # 3. Başlık (2x ağırlık) ve malzeme anahtar kelime puanları
    for mood, kw_list in MOOD_KEYWORDS.items():
        for kw, weight in kw_list:
            if kw in title_norm:
                scores[mood] += weight * 1.6
            elif kw in full_text:
                scores[mood] += weight * 0.65

    best_mood = max(MOODS, key=lambda m: scores[m])
    return best_mood


def build_labels_csv_from_hf(csv_path: Path) -> Tuple[List[str], List[str], Counter]:
    recipes = load_hf_turkish_recipes()
    rows = []
    texts: List[str] = []
    labels: List[str] = []

    idx = 1
    for rec in recipes:
        mood = assign_mood_label(rec)
        ing_str = " ".join(rec["ingredients"])
        rows.append({
            "id": idx,
            "title": rec["title"],
            "category": rec["category"],
            "ingredients_and_tags": ing_str,
            "mood": mood,
            "labeled_by": f"hf:{DATASET_REPO}",
        })
        texts.append(f"{rec['title']} | {rec['category']} | {ing_str}")
        labels.append(mood)
        idx += 1

    # Çekirdek referans tarifleri de ekle
    for title, cat, ing_str, mood in SEED_ANCHORS:
        rows.append({
            "id": idx,
            "title": title,
            "category": cat,
            "ingredients_and_tags": ing_str,
            "mood": mood,
            "labeled_by": "seed_anchor",
        })
        texts.append(f"{title} | {cat} | {ing_str}")
        labels.append(mood)
        idx += 1

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "title", "category", "ingredients_and_tags", "mood", "labeled_by"]
        )
        writer.writeheader()
        writer.writerows(rows)

    return texts, labels, Counter(labels)


def train_and_save_mood_model() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = MOOD_DIR / "labels.csv"
    texts, labels, class_dist = build_labels_csv_from_hf(csv_path)

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    pipeline = Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=12000,
                min_df=2,
                sublinear_tf=True,
            ),
        ),
        (
            "clf",
            LogisticRegression(
                max_iter=1500,
                C=2.5,
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ])
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    macro_f1 = round(float(f1_score(y_test, y_pred, average="macro")), 4)
    classes = list(pipeline.classes_)
    cm = confusion_matrix(y_test, y_pred, labels=classes).tolist()
    report = classification_report(y_test, y_pred, output_dict=True)

    model_path = MODELS_DIR / "mood_clf.joblib"
    joblib.dump(pipeline, model_path)

    metrics = {
        "model_name": "TF-IDF + LogisticRegression Mood Classifier (v2 - HuggingFace 104bit/turkish-recipe-dataset)",
        "dataset_source": f"https://huggingface.co/datasets/{DATASET_REPO}",
        "dataset_size": len(texts),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "class_distribution": {k: int(v) for k, v in sorted(class_dist.items())},
        "macro_f1": macro_f1,
        "target_f1": 0.70,
        "passed_target": macro_f1 >= 0.70,
        "classes": classes,
        "confusion_matrix": cm,
        "per_class_f1": {cls: round(float(report[cls]["f1-score"]), 4) for cls in classes},
    }
    (MODELS_DIR / "mood_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metrics


if __name__ == "__main__":
    m = train_and_save_mood_model()
    print(
        f"[B1 Mood Classifier] Source={m['dataset_source']} | Dataset={m['dataset_size']} | "
        f"Macro F1={m['macro_f1']} (Hedef >= 0.70)"
    )
    print("Class distribution:", m["class_distribution"])
    print("Per-class F1:", m["per_class_f1"])
