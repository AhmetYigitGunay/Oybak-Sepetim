# TarifimCepte — Katmanlı Sistem Mimarisi ve Sıra Diyagramı

## 1. Beş Katmanlı Dikey Dilim Mimarisi

```mermaid
flowchart TD
    subgraph L1["1 · İstemci Katmanı (Mobil Web + Flutter 3)"]
        UI_AUTH["Kayıt / Giriş · Anket · Kara Liste (Onur)"]
        UI_REC["Tarif Arama · Mod 1/2 · Ruh Hali (Ali Efe)"]
        UI_COOK["Adım Adım Rehber · Sayaç · Soru Sor (Yunus)"]
        UI_MKT["Market Ortalama Fiyat · Bütçe (Ahmet)"]
    end

    subgraph L2["2 · Backend Katmanı (FastAPI · SQLAlchemy 2 · Pydantic · JWT)"]
        R_AUTH["/auth/* · /users/me · /survey · /blacklist"]
        R_REC["POST /recommendations · /feedback"]
        R_COOK["/recipes/{id} · /cooking-sessions/*"]
        R_MKT["/market/search · /budget/estimate"]
    end

    subgraph L3["3 · Yapay Zeka Katmanı"]
        AI_A["A) Deterministik Kural Filtresi (rules.py)"]
        AI_B["B) Duygu (mood_clf.joblib) + Sıralama (ranker.joblib)"]
        AI_COST["Maliyet Hesabı (budget.py)"]
        AI_C["C) Adım Adım Dil Modeli + Alerjen Filtresi (llm_guide.py)"]
    end

    subgraph L4["4 · Veritabanı Katmanı (PostgreSQL / SQLite · Alembic)"]
        DB[("14 İlişkisel Tablo + vw_ingredient_price_summary")]
    end

    L1 -->|"REST JSON + Bearer JWT"| L2
    R_REC --> AI_A --> AI_COST --> AI_B
    R_COOK --> AI_C
    R_MKT --> AI_COST
    L2 --> DB
    L3 --> DB
```

## 2. Tarif Önerisi ve Adım Adım Pişirme Sıra Diyagramı

```mermaid
sequenceDiagram
    participant U as Mobil Web / Flutter
    participant API as FastAPI Backend
    participant A as A) Kural Filtresi
    participant B as B) Maliyet & Sıralama AI
    participant DB as Veritabanı
    participant LLM as C) Adım Adım Rehber AI

    U->>API: POST /recommendations {malzemeler, mod, bakiye, ruh_hali}
    API->>DB: Anket cevapları + Kara liste + Tarif & Fiyatları oku
    API->>A: Alerjen/Kara liste ele + Mod 1/Mod 2 kısıtlarını uygula
    A->>B: Aday tarifler + Eksik malzeme maliyeti <= bakiye kontrolü
    B-->>API: En iyi 5 tarif + kişiselleştirilmiş gerekçe
    API->>DB: recommendation_logs tablosuna kaydet
    API-->>U: 200 OK [Tarif kartları, eksik malzeme, en ucuz market & maliyet]
    U->>API: POST /cooking-sessions {recipe_id}
    API->>DB: Onaylı adımları ve kullanıcı kara listesini oku
    API->>LLM: Adım 1 metni + bağlam (tarif uydurmadan anlat)
    LLM-->>API: Samimi Türkçe anlatım (kara liste filtresinden geçmiş)
    API-->>U: Adım 1/n + Sayaç + Şef İpucu
```
