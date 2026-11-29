## Özelliğin Özeti ve Dikey Dilim (Vertical Slice)
- **İlgili Üye / Dilim:** [ ] Ahmet (Market & Bütçe) | [ ] Ali Efe (Öneri Motoru) | [ ] Onur (Auth, Profil & Kural Filtresi) | [ ] Yunus Emre (Tarif Verisi & LLM Rehber)
- **İlgili GitHub Issue:** #

## Değişen Katmanlar
- [ ] **Veri / Yapay Zeka (`data_pipeline/` veya `ml/`):**
- [ ] **Veritabanı & Göç (`backend/app/models/`, `backend/alembic/`):**
- [ ] **Backend API (`backend/app/routers/`, `docs/openapi.yaml`):**
- [ ] **Arayüz (`mobile/lib/features/`, `backend/app/web/`):**
- [ ] **Testler (`backend/tests/`, `mobile/test/`):**

## Güvenlik ve Kalite Kontrol Listesi
- [ ] `openapi.yaml` sözleşmesi ile istek/yanıt şemaları uyumlu.
- [ ] Kara liste / alerjen sızıntısı kontrolleri bozulmadı (`pytest backend/tests/test_rules_safety.py`).
- [ ] Yeni uç noktalar için `pytest` birim testleri eklendi ve tüm testler geçti.
- [ ] `.env` veya gizli anahtarlar repoya eklenmedi.

## Çapraz İnceleme (Cross-Review) Notları
> İnceleme eşleri: Ahmet ↔ Ali Efe · Onur ↔ Yunus Emre (4. haftadan sonra çapraz)
