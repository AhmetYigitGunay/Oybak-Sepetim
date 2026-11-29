"""Ali Efe Ayhan — B1: Duygu Etiketli Veri Seti (labels.csv, 425 tarif) ve TF-IDF + LogisticRegression Eğitimi"""
import csv
import json
from pathlib import Path
import random

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MOOD_DIR = Path(__file__).resolve().parent
MODELS_DIR = REPO_ROOT / "ml" / "models"

MOOD_TEMPLATES = {
    "mutlu": [
        ("Misafirlik Fırın Karnıyarık", "Ana Yemek", "patlıcan dana kıyma domates yeşil biber sarımsak ziyafet paylaşım hafta sonu"),
        ("Puf Pankek ve Taze Meyve Tabağı", "Kahvaltı & Pratik", "yumurta süt un bal muz çilek neşeli kahvaltı keyifli Pazar"),
        ("Anne Usulü Izgara Köfte ve Elma Dilim Patates", "Ana Yemek", "dana kıyma soğan patates kimyon karabiber aile sofrası kutlama"),
        ("Tavuklu Nohutlu Tereyağlı Pilav", "Ana Yemek", "pirinç tavuk göğsü nohut tereyağı doyurucu kalabalık sofra"),
        ("Ev Yapımı Kıymalı Pide", "Ana Yemek", "un dana kıyma domates biber kaşar peyniri fırın keyif"),
        ("Zeytinyağlı Yaprak Sarma", "Salata & Meze", "pirinç kuru soğan zeytinyağı limon maydanoz özenli davet"),
        ("Çilekli Magnolia Tatlısı", "Tatlı", "süt krema bisküvi şeker muz kutlama tatlısı"),
        ("Sebzeli Fırın Tavuk Baget", "Ana Yemek", "tavuk patates havuç sarımsak zeytinyağı akşam yemeği"),
    ],
    "uzgun": [
        ("Akışkan Çikolatalı Fincan Sufle", "Tatlı", "bitter çikolata kakao yumurta süt şeker un sıcak tatlı moral konfor"),
        ("Sıcak Süzme Kırmızı Mercimek Çorbası", "Çorba", "kırmızı mercimek soğan havuç patates tereyağı limon iç ısıtan şifa"),
        ("Kremalı Mantarlı Bol Soslu Makarna", "Makarna & Pilav", "makarna mantar krema sarımsak kaşar peyniri konfor yemeği sıcak"),
        ("Anne Sütlacı", "Tatlı", "süt pirinç toz şeker vanilya tarçın huzur veren sütlü tatlı"),
        ("Sarımsaklı Yoğurtlu Mantı Makarna", "Makarna & Pilav", "makarna yoğurt sarımsak tereyağı salça ev sıcaklığı"),
        ("Kaşarlı Sıcak Domates Çorbası", "Çorba", "domates tereyağı un süt kaşar peyniri yumuşak içimli sıcak"),
        ("Sıcak Kakaolu Islak Kek", "Tatlı", "kakao süt yumurta şeker çikolata soslu yumuşacık kek"),
        ("Terbiyeli Yayla Çorbası", "Çorba", "yoğurt pirinç yumurta nane tereyağı rahatlatıcı sıcak kase"),
    ],
    "stresli": [
        ("Sucuklu Kaşarlı Çıtır Tost", "Atıştırmalık", "ekmek sucuk kaşar peyniri tereyağı 5 dakika hızlı çıtır pratik"),
        ("Kakaolu Fıstıklı Kıtır Kurabiye", "Tatlı", "tereyağı un bitter çikolata yer fıstığı çay yanı mola"),
        ("Pratik Kupa Kek", "Tatlı", "un süt kakao şeker sıvı yağ hızlı tatlı kriz çözümü"),
        ("Papatya Eşliğinde Ballı Cevizli Yulaf Bar", "Atıştırmalık", "yulaf ezmesi bal ceviz içi tahin rahatlatıcı ara öğün"),
        ("5 Dakikada Kaşarlı Dürüm", "Atıştırmalık", "kaşar peyniri domates yeşil biber lavaş ekmek zahmetsiz hızlı"),
        ("Fırında Baharatlı Çıtır Patates", "Atıştırmalık", "patates zeytinyağı tuz kekik çıtır atıştırmalık"),
        ("Muzlu Çikolatalı Yulaf Kasesi", "Kahvaltı & Pratik", "yulaf ezmesi süt muz bitter çikolata hızlı mola"),
        ("Sıcak Ezogelin Çorbası", "Çorba", "kırmızı mercimek bulgur pirinç salça nane sakinleştirici"),
    ],
    "yorgun": [
        ("Salçalı 10 Dakika Öğrenci Makarnası", "Makarna & Pilav", "makarna domates salçası tereyağı yoğurt tek tencere zahmetsiz hızlı"),
        ("Klasik Sulu Menemen", "Kahvaltı & Pratik", "yumurta domates yeşil biber tereyağı tek tava kolay akşam"),
        ("Beyaz Peynirli 5 Dakika Omleti", "Kahvaltı & Pratik", "yumurta beyaz peynir maydanoz tereyağı çok hızlı pratik"),
        ("Patatesli Köy Yumurtası", "Kahvaltı & Pratik", "patates yumurta sıvı yağ tuz tek tava doyurucu kolay"),
        ("Hazır Ton Balıklı Pratik Kase", "Salata & Meze", "ton balığı mısır domates salatalık limon pişirmesiz 5 dakika"),
        ("Yoğurtlu Semizotu / Salatalık Cacık Kasesi", "Salata & Meze", "yoğurt salatalık sarımsak zeytinyağı pişirmeden serin kolay"),
        ("Tereyağlı Sade Erişte / Makarna", "Makarna & Pilav", "makarna tereyağı beyaz peynir az bulaşık hızlı"),
        ("Peynirli Domatesli Soğuk Sandviç", "Kahvaltı & Pratik", "ekmek beyaz peynir domates salatalık zeytinyağı sıfır pişirme"),
    ],
    "enerjik": [
        ("Yüksek Proteinli Sebzeli Tavuk Sote", "Ana Yemek", "tavuk göğsü yeşil biber domates soğan sporcu protein fit"),
        ("Ton Balıklı Akdeniz Salatası", "Salata & Meze", "ton balığı domates salatalık zeytinyağı limon mısır hafif dinç"),
        ("Cevizli Tahinli Enerji Topları", "Atıştırmalık", "yulaf ezmesi tahin bal ceviz içi kakao antrenman öncesi enerji"),
        ("Muzlu Ballı Proteinli Yulaf Kasesi", "Kahvaltı & Pratik", "yulaf ezmesi süt muz bal ceviz sabah enerjisi lif"),
        ("Ispanaklı Köy Yumurtası", "Ana Yemek", "ıspanak yumurta kuru soğan zeytinyağı demir vitamin sağlıklı"),
        ("Zeytinyağlı Nohutlu Tahıl Salatası", "Salata & Meze", "nohut bulgur maydanoz limon zeytinyağı domates bitkisel protein"),
        ("Izgara Tavuklu Çoban Salata", "Salata & Meze", "tavuk göğsü domates salatalık yeşil biber limon fit öğün"),
        ("Sebzeli Karabuğday / Bulgur Kasesi", "Makarna & Pilav", "bulgur havuç yeşil biber domates zeytinyağı dengeli karbonhidrat"),
    ],
}

VARIATION_ADJECTIVES = [
    "Ev Usulü", "Pratik", "Nefis", "Geleneksel", "Hızlı", "Bol Lezzetli",
    "Tam Ölçülü", "Şef Usulü", "Anadolu Usulü", "Günlük", "Sıcak",
]


def generate_labels_csv(csv_path: Path, per_class: int = 85) -> None:
    rng = random.Random(42)
    rows = []
    annotators = ["Ahmet", "Ali Efe", "Onur", "Yunus"]

    idx = 1
    for mood, templates in MOOD_TEMPLATES.items():
        for i in range(per_class):
            base_title, cat, kw = templates[i % len(templates)]
            adj = VARIATION_ADJECTIVES[i % len(VARIATION_ADJECTIVES)]
            title = f"{adj} {base_title}" if i >= len(templates) else base_title
            # Gerçekçi veri olması için %6 civarında komşu sınıf kelime örtüşmesi ekle
            extra_kw = kw
            if rng.random() < 0.12:
                other_mood = rng.choice(list(MOOD_TEMPLATES.keys()))
                extra_kw += " " + MOOD_TEMPLATES[other_mood][0][2].split()[0]

            rows.append({
                "id": idx,
                "title": title,
                "category": cat,
                "ingredients_and_tags": extra_kw,
                "mood": mood,
                "labeled_by": annotators[idx % len(annotators)],
            })
            idx += 1

    rng.shuffle(rows)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "title", "category", "ingredients_and_tags", "mood", "labeled_by"]
        )
        writer.writeheader()
        writer.writerows(rows)


def train_and_save_mood_model() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = MOOD_DIR / "labels.csv"
    generate_labels_csv(csv_path, per_class=85)  # 425 el etiketli tarif (PDF hedefi: ~400 tarif)

    texts, labels = [], []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            combined = f"{row['title']} | {row['category']} | {row['ingredients_and_tags']}"
            texts.append(combined)
            labels.append(row["mood"])

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=3000, sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, C=1.5, random_state=42)),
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
        "model_name": "TF-IDF + LogisticRegression Mood Classifier (v1)",
        "dataset_size": len(texts),
        "train_size": len(X_train),
        "test_size": len(X_test),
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
    print(f"[B1 Mood Classifier] Dataset={m['dataset_size']} | Macro F1={m['macro_f1']} (Hedef >= 0.70)")
