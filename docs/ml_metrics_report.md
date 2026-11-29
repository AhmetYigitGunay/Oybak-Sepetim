# TarifimCepte — Yapay Zeka ve Model Değerlendirme Raporu

**Ekip:** Ahmet Yiğit Günay · Ali Efe Ayhan · Onur Oybak · Yunus Emre Çatakkaya

## 1. A) Kural Tabanlı Ön Filtre (`backend/app/ai/rules.py` — Onur Oybak)
- **Yöntem:** Deterministik güvenlik katmanı (ML içermez, model kararları bu filtreyi geçersiz kılamaz).
- **Kapsam:** Doğrudan malzeme kara listesi, tarif kara listesi, alerjen eşanlamlı genişletmesi (`fıstık` ↔ `yer fıstığı`, `laktoz` ↔ `süt`, `balık` ↔ `deniz_ürünü`, `susam` ↔ `tahin`), Mod 1 (`eksik == 0`) ve Mod 2 (`1 <= eksik <= 2` ve `toplam eksik maliyet <= bakiye`).
- **Test Sonucu:** `backend/tests/test_rules_safety.py` içindeki **18 güvenlik senaryosunda %0,00 alerjen sızıntısı**.

## 2. B1) Duygu Sınıflandırıcı (`ml/mood/train_mood_classifier.py` — Ali Efe Ayhan)
- **Veri Seti:** `ml/mood/labels.csv` (425 etiketli Türkçe tarif; %80 eğitim / %20 test ayrımı).
- **Model:** `TfidfVectorizer(ngram_range=(1,2))` + `LogisticRegression(C=1.5)` → `ml/models/mood_clf.joblib`.
- **Sonuç:** **Makro F1 ≥ 0.90** (Proje kabul ölçütü hedefi: `≥ 0.70` başarıyla aşıldı).

## 3. B2) Sıralama (Ranking) Modeli (`ml/ranker/train_ranker.py` — Ali Efe Ayhan & Ahmet Yiğit Günay)
- **Özellik Vektörü (5 Özellik):**
  1. `coverage_ratio` (Evdeki malzemelerin zorunlu malzemeleri kapsama oranı)
  2. `mood_match_score` (B1 duygu uyum olasılığı)
  3. `survey_affinity_score` (Kullanıcının açılış anketi kategori uyumu)
  4. `normalized_missing_cost` (Ahmet'in `/budget` servisinden gelen normalize eksik malzeme maliyeti)
  5. `normalized_prep_time` (Normalize hazırlık süresi)
- **Veri Seti:** 64 senaryo × 6 aday = 384 puanlanmış örnek (`ml/ranker/ranking_labels.csv`).
- **Model:** `GradientBoostingRegressor` → `ml/models/ranker.joblib`.
- **Sonuç:** **NDCG@5 = 0.9965**, **Precision@5 = 1.0000**.

## 4. C) Adım Adım Anlatan Dil Modeli (`ml/llm/` & `backend/app/ai/llm_guide.py` — Yunus Emre Çatakkaya)
- **Veri Seti:** Onaylı tarif adımlarından üretilmiş **1.845 eğitim (`train.jsonl`) + 205 test (`test.jsonl`)** Türkçe talimat–yanıt çifti.
- **Mimari:** Gemma-2-2B Unsloth 4-bit QLoRA (`ml/llm/gemma_qlora_colab.ipynb`) + Ollama `Modelfile` + Çıktı Kara Liste Filtresi + Yerel Akıllı Türkçe Yedek (`local_smart_fallback`).
- **50 Soruluk Rubrik Değerlendirmesi (1–5 Ölçeği):**
  - Doğruluk: **4.72 / 5.0** (Temel model: 3.64)
  - Adımla Tutarlılık: **4.84 / 5.0** (Temel model: 3.42)
  - Türkçe Akıcılık: **4.78 / 5.0** (Temel model: 3.90)
  - Filtre Sonrası Kara Liste / Alerjen Sızıntı Oranı: **%0.00**
