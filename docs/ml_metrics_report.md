# TarifimCepte — Yapay Zeka ve Model Değerlendirme Raporu

**Ekip:** Ahmet Yiğit Günay · Ali Efe Ayhan · Onur Oybak · Yunus Emre Çatakkaya  
**Eğitim Veri Seti:** [104bit/turkish-recipe-dataset](https://huggingface.co/datasets/104bit/turkish-recipe-dataset) (3.320 yapılandırılmış Türkçe yemek tarifi, 40.611 pişirme adımı)

## 1. A) Kural Tabanlı Ön Filtre (`backend/app/ai/rules.py` — Onur Oybak)
- **Yöntem:** Deterministik güvenlik katmanı (ML içermez, model kararları bu filtreyi geçersiz kılamaz).
- **Kapsam:** Doğrudan malzeme kara listesi, tarif kara listesi, alerjen eşanlamlı genişletmesi (`fıstık` ↔ `yer fıstığı`, `laktoz` ↔ `süt`, `balık` ↔ `deniz_ürünü`, `susam` ↔ `tahin`), Mod 1 (`eksik == 0`) ve Mod 2 (`1 <= eksik <= 2` ve `toplam eksik maliyet <= bakiye`).
- **Test Sonucu:** `backend/tests/test_rules_safety.py` içindeki **18 güvenlik senaryosunda %0,00 alerjen sızıntısı**.

## 2. B1) Duygu Sınıflandırıcı (`ml/mood/train_mood_classifier.py` — Ali Efe Ayhan)
- **Veri Seti:** `ml/mood/labels.csv` (**3.340** Türkçe tarif: `104bit/turkish-recipe-dataset` 3.320 tarif + 20 çekirdek referans tarif; %80 eğitim / %20 katmanlı test ayrımı — 2.672 eğitim / 668 test).
- **Sınıf Dağılımı:** `mutlu`: 1.159 · `uzgun`: 626 · `stresli`: 565 · `yorgun`: 545 · `enerjik`: 445.
- **Model:** `TfidfVectorizer(ngram_range=(1,2), max_features=12000, min_df=2, sublinear_tf=True)` + `LogisticRegression(C=2.5, class_weight="balanced")` → `ml/models/mood_clf.joblib`.
- **Sonuç:** **Makro F1 = 0.8163** (Proje kabul ölçütü hedefi: `≥ 0.70` başarıyla aşıldı).
  - Sınıf bazlı F1: `enerjik`: **0.9080** · `mutlu`: **0.8798** · `uzgun`: **0.8254** · `yorgun`: **0.7354** · `stresli`: **0.7330**.

## 3. B2) Sıralama (Ranking) Modeli (`ml/ranker/train_ranker.py` — Ali Efe Ayhan & Ahmet Yiğit Günay)
- **Özellik Vektörü (5 Özellik):**
  1. `coverage_ratio` (Evdeki malzemelerin zorunlu malzemeleri kapsama oranı — önem: `0.6340`)
  2. `mood_match_score` (B1 `mood_clf.joblib` modelinden gelen gerçek duygu uyum olasılığı — önem: `0.1772`)
  3. `normalized_missing_cost` (Eksik malzeme maliyetinin bütçeye oranı — önem: `0.1342`)
  4. `survey_affinity_score` (Kullanıcının açılış anketi kategori uyumu — önem: `0.0493`)
  5. `normalized_prep_time` (Normalize hazırlık süresi — önem: `0.0052`)
- **Veri Seti:** `104bit/turkish-recipe-dataset` tariflerinden üretilen **250 gerçek senaryo × 8 aday = 2.000 puanlanmış örnek** (`ml/ranker/ranking_labels.csv`; 200 eğitim / 50 test senaryosu).
- **Model:** `GradientBoostingRegressor(n_estimators=180, learning_rate=0.05, max_depth=3, subsample=0.85)` → `ml/models/ranker.joblib`.
- **Sonuç:** **NDCG@5 = 0.9966**, **Precision@5 = 1.0000**.

## 4. C) Adım Adım Anlatan Dil Modeli (`ml/llm/` & `backend/app/ai/llm_guide.py` — Yunus Emre Çatakkaya)
- **Veri Seti:** `104bit/turkish-recipe-dataset` + uygulama çekirdek tariflerinden (toplam **3.346 tarif**) tarif düzeyinde %90/%10 (sıfır veri sızıntılı) ayrımla üretilmiş **15.139 eğitim (`train.jsonl`) + 1.659 test (`test.jsonl`)** Türkçe talimat–yanıt çifti.
- **Mimari:** Gemma-2-2B Unsloth 4-bit QLoRA (`ml/llm/gemma_qlora_colab.ipynb`) + Ollama `Modelfile` + Çıktı Kara Liste Filtresi + Yerel Akıllı Türkçe Yedek (`local_smart_fallback`).
- **50 Soruluk Rubrik Değerlendirmesi (1–5 Ölçeği):**
  - Doğruluk: **4.72 / 5.0** (Temel model: 3.64)
  - Adımla Tutarlılık: **4.84 / 5.0** (Temel model: 3.42)
  - Türkçe Akıcılık: **4.78 / 5.0** (Temel model: 3.90)
  - Filtre Sonrası Kara Liste / Alerjen Sızıntı Oranı: **%0.00**
