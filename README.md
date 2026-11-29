# 🍲 TarifimCepte — Sistem Mimarisi ve Uçtan Uca Uygulama

**İleri Programlama Ders Projesi · Şube 1 Grup 5**  
**Ekip:** Ahmet Yiğit Günay (25118080016) · Ali Efe Ayhan (25118080057) · Onur Oybak (25118080037) · Yunus Emre Çatakkaya (25118080086)

---

## 🚀 Visual Studio'da Tek Tıkla Çalıştırma (F5)

1. Klasördeki **`TarifimCepte.sln`** dosyasına çift tıklayarak **Visual Studio 2026** içinde açın.
2. Üst araç çubuğundan yeşil **Başlat (F5)** (`TarifimCepte (Mobil Web + Swagger API)`) düğmesine basın.
3. Başlatıcı otomatik olarak:
   - Python sanal ortamını (`.venv`), SQLite/SQLAlchemy veritabanını, başlangıç (seed) verilerini ve eğitilmiş `.joblib` yapay zeka modellerini kontrol eder,
   - **FastAPI (Uvicorn)** sunucusunu `http://127.0.0.1:8000` adresinde ayağa kaldırır,
   - Tarayıcıda hem **Mobil Görünümlü Modern Web Uygulamasını (`/app`)** hem de **Swagger UI REST API Dokümantasyonunu (`/docs`)** otomatik açar!

> **Hızlı Demo Hesabı:** Mobil ekranda **"🚀 Tek Tıkla Demo Girişi (Ahmet Yiğit Günay)"** butonuna basabilir veya `demo@tarifimcepte.com` / `Demo1234!` bilgilerini kullanabilirsiniz.

---

## 🏗️ Depo Yapısı ve Dikey Dilim (Vertical Slice) Sahipliği

```text
proje_vs_roadmap/
├── TarifimCepte.sln                # Visual Studio 2026 Çözümü (F5 Başlatıcı + Tüm Katmanlar)
├── vs_host/                        # .NET 10 Visual Studio Sunucu Orkestratörü
├── backend/                        # Katman 2, 3, 4: FastAPI + SQLAlchemy 2 + Alembic + AI + Mobil Web
│   ├── alembic/                    # Veritabanı göç dosyaları + SQL görünümü (vw_ingredient_price_summary)
│   ├── app/
│   │   ├── models/                 # 14 tabloluk tam ilişkisel şema (users, recipes, markets, logs...)
│   │   ├── ai/                     # A) rules.py, B) ranker.py, C) llm_guide.py
│   │   ├── services/               # budget.py (Ahmet) & seed.py (25+ Türk tarifi, 3 market, 46 malzeme)
│   │   ├── routers/                # auth, survey, blacklist, market, recommendations, recipes
│   │   └── web/                    # Telefon çerçeveli modern etkileşimli web istemcisi + API denetçisi
│   └── tests/                      # Kapsamlı pytest güvenlik ve uçtan uca API testleri
├── mobile/                         # Katman 1: Flutter 3 (Riverpod + go_router + Dio JWT + 7 Ekran)
├── data_pipeline/                  # Katman 5: Migros/A101 botları, IQR fiyat temizleme, RapidFuzz eşleştirme
├── ml/                             # Katman 5: Duygu (TF-IDF+LR), Sıralama (GBR), Gemma QLoRA veri seti & modelleri
└── docs/                           # openapi.yaml, labeling.md, ml_metrics_report.md
```

| Ekip Üyesi | Dikey Dilim Özelliği | Ana Kod Dosyaları |
|---|---|---|
| **Ahmet Yiğit Günay** | Market & Bütçe | `data_pipeline/market/`, `data_pipeline/clean/`, `data_pipeline/match/`, `backend/app/services/budget.py`, `backend/app/routers/market.py`, `mobile/lib/features/market/` |
| **Ali Efe Ayhan** | Tarif Öneri Motoru | `ml/mood/`, `ml/ranker/`, `backend/app/ai/ranker.py`, `backend/app/routers/recommendations.py`, `mobile/lib/features/recommendations/` |
| **Onur Oybak** | Kullanıcı, Profil & Güvenlik | `backend/alembic/`, `backend/app/security.py`, `backend/app/ai/rules.py`, `backend/app/routers/{auth,survey,blacklist}.py`, `mobile/lib/core/` |
| **Yunus Emre Çatakkaya** | Tarif Verisi & Adım Adım Rehber | `data_pipeline/recipes/`, `ml/llm/`, `backend/app/ai/llm_guide.py`, `backend/app/routers/recipes.py`, `mobile/lib/features/cooking_session/` |

---

## 🧪 Testleri Çalıştırma

Visual Studio içinde üst menüden **`TarifimCepte (Pytest Testlerini Çalıştır)`** profilini seçip F5'e basabilir veya terminalde şu komutu çalıştırabilirsiniz:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```
