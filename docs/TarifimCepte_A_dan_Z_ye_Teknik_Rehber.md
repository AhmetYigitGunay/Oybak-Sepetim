# TarifimCepte — A'dan Z'ye Sistem Mimarisi, Satır Satır Kod Analizi ve Mühendislik Kararları Rehberi

**Proje:** TarifimCepte (İleri Programlama Ders Projesi · Şube 1 · Grup 5)  
**Ekip:** Ahmet Yiğit Günay (25118080016) · Ali Efe Ayhan (25118080057) · Onur Oybak (25118080037) · Yunus Emre Çatakkaya (25118080086)  
**Tarih:** 12 Aralık 2026  
**Kapsam:** Tüm katmanların (İstemci · Backend · Yapay Zeka A/B/C · Veritabanı · Canlı ETL Veri Hattı · Visual Studio Host · Testler) satır satır teknik açıklaması ve alternatif teknolojilere kıyasla tasarım gerekçeleri.

---

## İçindekiler

1. Proje Vizyonu, Problem Tanımı ve 5 Katmanlı Dikey Dilim Mimarisi
2. Teknoloji Seçimleri: "Neden Bu, Neden Diğeri Değil?" Karşılaştırma Matrisi
3. Veritabanı Mimarisi: 14 İlişkisel Tablo, SQLAlchemy 2.0, Alembic ve SQL Görünümü
4. Kimlik Doğrulama, Güvenlik, Açılış Anketi ve Kara Liste (Onur Oybak)
5. Yapay Zeka Katmanı A: Deterministik Kural ve Alerjen Kalkanı (`rules.py`)
6. Yapay Zeka Katmanı B1 & B2: HuggingFace Veri Seti, Duygu Sınıflandırıcı ve Sıralama Motoru (Ali Efe Ayhan)
7. Yapay Zeka Katmanı C: Adım Adım Pişirme Rehberi, Devre Kesici ve Güvenli LLM (Yunus Emre Çatakkaya)
8. Canlı Market Fiyatları, ETL Veri Hattı ve Paket Bazlı Bütçe Motoru (Ahmet Yiğit Günay)
9. FastAPI Uygulama Yaşam Döngüsü ve REST API Uç Nokta Kataloğu
10. İstemci Katmanı: Mobil Web Uygulaması (`backend/app/web/`) ve Flutter 3 (`mobile/`)
11. Visual Studio Orkestratörü (`vs_host/Program.cs`) ve Otomatik Test Güvencesi (`pytest`)
12. Kurulum, Çalıştırma, Yeniden Eğitim ve Bakım Komutları Hızlı Başvuru Kartı

---

## 1. Proje Vizyonu, Problem Tanımı ve 5 Katmanlı Dikey Dilim Mimarisi

**TarifimCepte**, kullanıcının evinde halihazırda bulunan malzemeleri, o anki **ruh halini** (`mutlu`, `uzgun`, `stresli`, `yorgun`, `enerjik`), **alerjen/kara liste profilini** ve **market bütçesini** tek bir karar motorunda birleştiren uçtan uca bir akıllı mutfak ve market asistanıdır.

### 1.1 Sistem Nasıl Çalışır? (5 Katman)

| Katman | Teknoloji | Görev |
|---|---|---|
| **Katman 1 — İstemci** | Mobil Web (HTML5/CSS3/Vanilla JS) + Flutter 3 (Dart, Riverpod, go_router, Dio) | Kayıt, adım adım açılış anketi, malzeme/mod/ruh hali seçimi, market arama, pişirme rehberi |
| **Katman 2 — API & İş Mantığı** | FastAPI + Pydantic v2 + PyJWT + Bcrypt | REST JSON uç noktaları, şema doğrulama, JWT oturum ve kullanıcı izolasyonu |
| **Katman 3 — Yapay Zeka** | A) `rules.py` · B1) `mood_clf.joblib` · B2) `ranker.joblib` · C) `llm_guide.py` | Sıfır alerjen sızıntılı filtreleme, duygu tahmini, GBR sıralama, adım adım rehberlik |
| **Katman 4 — Veritabanı** | SQLite (WAL) / PostgreSQL + SQLAlchemy 2.0 + Alembic | 14 ilişkisel tablo, bileşik indeksler ve `vw_ingredient_price_summary` SQL görünümü |
| **Katman 5 — Veri Hattı & ML** | `data_pipeline/` + `ml/` (HuggingFace 3.320 tarif + MarketFiyatı API) | 7 zincir marketten canlı fiyat çekme, IQR temizlik, RapidFuzz eşleştirme, model eğitimi |

### 1.2 Neden Dikey Dilim (Vertical Slice) Mimarisi Seçildi?

Geleneksel **yatay katmanlı** (bir kişi sadece frontend, bir kişi sadece DB, bir kişi sadece backend) dağılım yerine **Dikey Dilim (Vertical Slice)** seçildi:

| Ekip Üyesi | Dikey Dilim | Sahiplendiği Dosyalar |
|---|---|---|
| **Ahmet Yiğit Günay** | Market & Bütçe | `data_pipeline/market/`, `clean/`, `match/`, `backend/app/services/budget.py`, `routers/market.py`, `mobile/.../market/` |
| **Ali Efe Ayhan** | Tarif Öneri Motoru | `ml/mood/`, `ml/ranker/`, `backend/app/ai/ranker.py`, `routers/recommendations.py`, `mobile/.../recommendations/` |
| **Onur Oybak** | Profil, Anket & Güvenlik | `backend/alembic/`, `security.py`, `ai/rules.py`, `routers/{auth,survey,blacklist}.py`, `mobile/lib/core/` |
| **Yunus Emre Çatakkaya** | Tarif & Adım Adım Rehber | `data_pipeline/recipes/`, `ml/llm/`, `ai/llm_guide.py`, `routers/recipes.py`, `mobile/.../cooking_session/` |

**Neden Yatay Katman Yerine Dikey Dilim?**
- **Bağımsız teslimat:** Her ekip üyesi kendi özelliğini veritabanından UI'a kadar uçtan uca test edebilir; "backend bitmediği için frontend bekliyor" darboğazı ortadan kalkar.
- **Git birleştirme (merge) çakışması minimumdur:** Herkes kendi router, test, ML ve ekran dosyalarında çalışır.
- **Akademik ve endüstriyel sahiplik:** Her özelliğin sorumluluğu (kod + test + metrik) tek bir kişide net biçimde ölçülebilir.

---

## 2. Teknoloji Seçimleri: "Neden Bu, Neden Diğeri Değil?" Karşılaştırma Matrisi

Her mimari kararın bilinçli bir gerekçesi vardır. Aşağıdaki tablo projedeki her kritik seçimin alternatifleriyle teknik karşılaştırmasını özetler:

| Alan | Seçilen Teknoloji | Değerlendirilen Alternatifler | Neden Bu Seçildi? |
|---|---|---|---|
| **Web API Çatısı** | **FastAPI** | Django, Flask, Express.js | Python ekosistemi (scikit-learn, pandas, httpx) ile yerel uyum; Pydantic v2 ile otomatik tip doğrulama; `/docs` altında sıfır eforla canlı Swagger/OpenAPI dokümantasyonu; yüksek performanslı ASGI mimarisi. Django gereksiz ağır (monolitik admin/template yükü); Flask'ta şema doğrulama ve OpenAPI elle kurulmalı; Express.js ile Python ML modellerini aynı süreçte çalıştırmak için ayrı mikroservis gerekirdi. |
| **ORM & Veri Erişimi** | **SQLAlchemy 2.0** (`Mapped`, `selectinload`) | Raw SQL, Django ORM, Peewee | SQLAlchemy 2.0 tam statik tip desteği (`Mapped[...]`) sunar, SQLite ile geliştirme yapıp tek `.env` satırıyla PostgreSQL'e geçmeye izin verir. `selectinload` + `joinedload` ile N+1 sorgu problemi ve Kartezyen çarpım şişmesi önlenir. |
| **Veritabanı** | **SQLite (WAL modu) + PostgreSQL uyumlu şema** | Yalnızca PostgreSQL, MongoDB (NoSQL) | İlişkisel veri modeli (tarif↔malzeme↔fiyat↔market↔kara liste) çoktan-çoğa bağlar ve `FOREIGN KEY ON DELETE CASCADE` bütünlüğü gerektirir; NoSQL (MongoDB) burada alerjen tutarlılığı için risk oluşturur. SQLite WAL modu sayesinde proje hiçbir harici DB kurulumu gerektirmeden Visual Studio'da F5 ile anında açılır; üretimde `DATABASE_URL` değiştirilerek PostgreSQL'e geçilebilir. |
| **Şema Göçü** | **Alembic** | Manuel `ALTER TABLE` betikleri | Veritabanı şema değişikliklerini (`001_initial_full_schema.py`, `002_market_price_refresh_view.py`) sürüm kontrollü, tekrarlanabilir ve geri alınabilir (upgrade/downgrade) kılar. |
| **Kimlik & Parola** | **Bcrypt (`rounds=10`) + PyJWT (HS256)** | MD5/SHA-256, Server-side Session Cookie | SHA-256 hızlı olduğu için kaba kuvvet saldırılarına açıktır; Bcrypt kasıtlı olarak yavaş ve her parola için benzersiz tuz (salt) üretir. JWT durumsuz (stateless) olduğu için hem Mobil Web hem de Flutter `Dio` istemcisi aynı `Authorization: Bearer <token>` başlığını sorunsuz kullanır. |
| **B1 Duygu Modeli** | **TF-IDF (1-2 gram) + LogisticRegression** | BERTurk Fine-Tuning, Naive Bayes, Kural Tabanlı | 3.340 Türkçe tarifle eğitim süresi < 2 saniye, çıkarım süresi < 2 milisaniye ve model boyutu ~1 MB'dır. GPU gerektirmez, `predict_proba` ile kalibre edilmiş olasılık döndürür ve **Macro F1 = 0.8163** ile hedefi (`≥ 0.70`) fazlasıyla aşar. BERTurk fine-tuning ~500 MB model ve GPU gerektirir, çıkarım gecikmesini 50-100x artırır. |
| **B2 Sıralama Modeli** | **GradientBoostingRegressor** | Sabit ağırlıklı formül, Derin Öğrenme (MLP), LightGBM | 5 sayısal tablosal özellik (`coverage_ratio`, `mood_match_score`, `survey_affinity_score`, `normalized_missing_cost`, `normalized_prep_time`) üzerinde doğrusal olmayan etkileşimleri (ör. düşük kapsama + yüksek maliyet cezası) yakalar, ek C++ derleme bağımlılığı olmadan saf `scikit-learn` ile çalışır (**NDCG@5 = 0.9966**). |
| **C Dil Modeli (LLM)** | **Gemma-2-2B QLoRA (Ollama) + Devre Kesici + Yerel Akıllı Yedek** | OpenAI/Gemini Bulut API, Yalnızca Ham Ollama | Bulut API'ler API anahtarı, internet ve ücret gerektirir; ayrıca veri gizliliği kısıtı vardır. Yerel Ollama kapalıysa Windows'ta her istekte 4+ sn TCP zaman aşımı yaşanır. Bu yüzden milisaniyelik TCP port kontrolü + 60 sn devre kesici + çıktı alerjen filtresi + 12 kategorili yerel akıllı Türkçe yedek mimarisi kuruldu. |
| **Canlı Market Verisi** | **Resmi MarketFiyatı API (`api.marketfiyati.org.tr`)** | Selenium / Playwright HTML Scraping | Zincir marketlerin web siteleri Cloudflare/bot korumalıdır ve HTML sınıfları sık değişir. TÜBİTAK / Ticaret Bakanlığı'nın resmi açık verisi `api.marketfiyati.org.tr` tek bir yasal JSON API üzerinden **7 zincir marketin** (Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi, Hakmar) anlık fiyatlarını verir. |
| **Maliyet Hesabı** | **Tam Market Paketi Birimi (`ceil(ihtiyaç / paket)`)** | Tarif Porsiyonu Orantılama (`1 yk = 5.70 ₺`) | Marketten 1 yemek kaşığı tereyağı (5.70 ₺) satın alınamaz; gerçek hayatta en küçük satılan paket (ör. 250 g = 89.30 ₺) alınır. Paket bazlı hesap, bütçe filtresini gerçekçi kılar. |
| **Web İstemcisi** | **Saf HTML5 + CSS3 + Vanilla JS (`backend/app/web/`)** | React / Next.js / Vue | Node.js / `npm install` / Webpack derleme zinciri gerektirmez; FastAPI `StaticFiles` ile doğrudan sunulur, Visual Studio'da tek F5 ile çalışır ve sıfır bağımlılık taşır. |
| **Sunucu Orkestratörü** | **.NET 10 Konsol Host (`vs_host/Program.cs`)** | Yalnızca `.bat` betiği veya Docker | Visual Studio 2026 içinde `.sln` açıp F5'e basıldığında `.venv` kontrolü, model eğitimi, Uvicorn başlatma, `/health` bekleme, tarayıcı açma ve Shift+F5 ile alt süreci temiz kapatma işlemlerini tek tıkla yönetir. |

---

## 3. Veritabanı Mimarisi: 14 İlişkisel Tablo, SQLAlchemy 2.0, Alembic ve SQL Görünümü

### 3.1 `backend/app/database.py` — Satır Satır İnceleme

- **Satır 7–20 (`_build_engine`):**
  - `check_same_thread=False`: SQLite varsayılan olarak bağlantıyı yalnızca oluşturulduğu iş parçacığında (thread) kullanmaya izin verir. FastAPI senkron uç noktaları bir iş parçacığı havuzunda (threadpool) çalıştırdığı için bu ayar zorunludur.
  - `PRAGMA foreign_keys=ON`: SQLite varsayılan olarak yabancı anahtar (`FOREIGN KEY`) kısıtlarını uygulamaz! Bu pragma olmadan `ON DELETE CASCADE` çalışmaz. Her bağlantıda açılması veri bütünlüğünü garanti eder.
  - `PRAGMA journal_mode=WAL` (Write-Ahead Logging): Okuyucuların yazıcıları, yazıcıların okuyucuları kilitlemesini (`database is locked`) önler; aynı anda hem API hem de `--live` ETL çalışırken yüksek eşzamanlılık sağlar.
  - `PRAGMA synchronous=NORMAL`: WAL modunda güvenli ve yüksek hızlı disk yazımı sağlar.
- **Satır 24 (`SessionLocal`):** `autoflush=False, autocommit=False, expire_on_commit=False`. `expire_on_commit=False` sayesinde `db.commit()` sonrasında nesne özelliklerine (ör. `user.id`, `rec_log.id`) erişirken fazladan `SELECT` sorgusu atılmaz.
- **Satır 31–37 (`get_db`):** FastAPI `Depends(get_db)` jeneratörü; her HTTP isteğine izole bir oturum açar, `finally: db.close()` ile hata olsa bile bağlantıyı mutlaka kapatır (connection leak önlenir).

### 3.2 14 İlişkisel Tablo ve Sorumlulukları

| # | Tablo Adı | Dosya | Temel Sütunlar ve Kısıtlar | Tasarım Nedeni |
|---|---|---|---|---|
| 1 | `users` | `models/user.py` | `id`, `email (UNIQUE, INDEX)`, `password_hash`, `full_name`, `created_at` | E-posta tekilliği ve hızlı giriş sorgusu; `cascade="all, delete-orphan"` ile kullanıcı silinince tüm kişisel verileri temizlenir. |
| 2 | `survey_questions` | `models/user.py` | `id`, `code (UNIQUE)`, `mood`, `question_text`, `options_json (JSON)`, `display_order` | Seçenek listesinin `JSON` tutulması anket kategorileri çeşitlendirildiğinde şema göçü gerektirmeden esneklik sağlar. |
| 3 | `survey_answers` | `models/user.py` | `id`, `user_id (FK, INDEX)`, `question_id (FK)`, `mood`, `answer_json`, `updated_at` | Kullanıcının her ruh hali için tercih ettiği (`preferred_categories`) ve kaçındığı (`avoid_categories`) kategorileri saklar. |
| 4 | `blacklist_items` | `models/user.py` | `id`, `user_id (FK, INDEX)`, `ingredient_id (FK, NULL)`, `recipe_id (FK, NULL)`, `allergen_tag`, `reason` | Tek bir tabloda hem tekil malzeme, hem tarif hem de genel alerjen etiketi (`laktoz`, `gluten` vb.) yasaklamayı mümkün kılar. |
| 5 | `ingredients` | `models/recipe.py` | `id`, `name`, `canonical (UNIQUE, INDEX)`, `category`, `unit`, `allergen_tags (JSON)`, `is_pantry_staple` | `canonical` (ör. `kuru sogan`) Türkçe büyük/küçük harf ve aksan farklarını yok eder; `is_pantry_staple` temel kileri işaretler. |
| 6 | `recipes` | `models/recipe.py` | `id`, `title (INDEX)`, `category (INDEX)`, `description`, `servings`, `prep_min`, `difficulty`, `calories`, `image_emoji` | Tarif üst verileri; `steps` ilişkisi `order_by="RecipeStep.step_no"` ile her zaman doğru sırayla gelir. |
| 7 | `recipe_ingredients` | `models/recipe.py` | `id`, `recipe_id (FK, INDEX)`, `ingredient_id (FK, INDEX)`, `quantity`, `unit`, `is_optional` | Tarif–malzeme çoktan-çoğa köprü tablosu; `is_optional` Mod 1'de opsiyonel malzemelerin tarifi elemesini engeller. |
| 8 | `recipe_steps` | `models/recipe.py` | `id`, `recipe_id (FK)`, `step_no`, `instruction`, `timer_sec`, `tip` + `INDEX(recipe_id, step_no)` | Adım adım pişirme rehberi ve zamanlayıcı verisi; LLM asla bu tablo dışından adım uydurmaz. |
| 9 | `cooking_sessions` | `models/recipe.py` | `id`, `user_id (FK, INDEX)`, `recipe_id (FK)`, `current_step`, `status`, `qa_history_json` | Aktif/tamamlanmış pişirme oturumu durumunu ve sabit soru-cevap geçmişini kalıcı saklar. |
| 10 | `markets` | `models/market.py` | `id`, `name (UNIQUE)`, `base_url`, `logo_badge` | 7 zincir marketin üst bilgileri (Migros, A101, CarrefourSA, BİM, ŞOK, Tarım Kredi, Hakmar). |
| 11 | `market_products` | `models/market.py` | `id`, `market_id (FK)`, `ingredient_id (FK, SET NULL)`, `raw_name`, `price`, `unit_size`, `normalized_unit_price`, `normalized_unit`, `match_confidence`, `scraped_at` | `SET NULL` sayesinde bir malzeme silinse bile ham market ürünü kaybolmaz; `(ingredient_id, scraped_at)` bileşik indeksi en güncel fiyatları hızla çeker. |
| 12 | `ingredient_prices` | `models/market.py` | `ingredient_id (PK, FK)`, `avg_unit_price`, `min_unit_price`, `max_unit_price`, `unit`, `sample_count`, `updated_at` | IQR temizliği sonrası önbelleklenmiş özet tablo; her öneri isteğinde binlerce market ürününü tekrar ortalamak yerine O(1) okuma sağlar. |
| 13 | `recipe_mood_tags` | `models/ai_log.py` | `id`, `recipe_id (FK)`, `mood`, `score`, `source` + `INDEX(recipe_id, mood)` | Tarifin 5 ruh haline dair önsel uyum skorları (B1 ML modeliyle harmanlanır). |
| 14 | `recommendation_logs` | `models/ai_log.py` | `id`, `user_id (FK, INDEX)`, `request_json`, `result_ids`, `chosen_id (FK, SET NULL)`, `feedback (1-5)`, `feedback_note` | Kullanıcının önerilere verdiği yıldız puanlarını saklar (B3 sürekli öğrenme geri bildirim döngüsü). |

### 3.3 SQL Görünümü (`vw_ingredient_price_summary`) ve Başlangıç Verisi (`seed.py`)

`backend/app/main.py` (satır 27–41) ve `backend/alembic/versions/002_market_price_refresh_view.py` içinde tanımlanan `vw_ingredient_price_summary` görünümü, `market_products` ile `ingredients` tablolarını birleştirerek anlık ortalama/min/max birim fiyatı SQL düzeyinde hesaplar.

**`backend/app/services/seed.py` içindeki kritik mühendislik detayı (`_sync_survey_and_recipes`):**
- İlk kurulumda `seed_database_if_empty` 46 malzemeyi (10 temel kiler dahil: `Su`, `Tuz`, `Sıvı Yağ`, `Karabiber`, `Zeytinyağı`, `Kuru Soğan`, `Sarımsak`, `Patates`, `Domates Salçası`, `Toz Şeker`), 3 başlangıç marketini, 5 anket sorusunu, 29 Türk tarifini ve demo hesabını (`demo@tarifimcepte.com` / `Demo1234!`) yükler.
- Veritabanı zaten mevcutsa `_sync_survey_and_recipes(db)` çalışır: kullanıcı hesaplarını veya geçmişini **silmeden** güncellenmiş anket başlık/seçeneklerini, temel kiler bayraklarını (`is_pantry_staple`) ve sonradan eklenen yeni tarifleri (ör. `Ispanaklı Kaşarlı Omlet`, `Ispanaklı Domatesli Kaşarlı Makarna`, `Biberli Mısırlı Ispanak Sote`) mevcut veritabanına eşitler.

---

## 4. Kimlik Doğrulama, Güvenlik, Açılış Anketi ve Kara Liste (Onur Oybak)

### 4.1 `backend/app/security.py` — Satır Satır Analiz

- `bearer_scheme = HTTPBearer(auto_error=False)` (satır 14): `auto_error=False` seçilmiştir; çünkü FastAPI'nin varsayılan İngilizce `"Not authenticated"` hatası yerine kendi Türkçe `401` mesajımızı (`"Oturum açmanız gerekiyor (Bearer JWT eksik)."`) ve `WWW-Authenticate: Bearer` başlığını döndürmek istiyoruz.
- `hash_password` (satır 17–19): `bcrypt.gensalt(rounds=10)` her kayıt için rastgele 128-bit tuz üretir. İki kullanıcı aynı parolayı seçse bile veritabanındaki hash tamamen farklıdır (rainbow table saldırılarına karşı korumalı).
- `verify_password` (satır 22–26): `bcrypt.checkpw` sabit zamanlı (constant-time) karşılaştırma yaparak zamanlama saldırılarını (timing attack) engeller; bozuk hash gelirse `ValueError` yakalanıp güvenli biçimde `False` döner.
- `create_access_token` (satır 29–39): `sub` (kullanıcı ID'si string olarak — RFC 7519 standardı), `email`, `exp` (24 saat = 1440 dk) ve `iat` (UTC) alanlarını `HS256` ile imzalar.
- `get_current_user` (satır 42–71): Her korumalı uç noktada `Depends(get_current_user)` ile çağrılır; imzayı doğrular, `sub`'dan `user_id` çıkarır ve kullanıcının hâlâ veritabanında var olduğunu (`db.get(User, user_id)`) teyit eder.

### 4.2 `auth.py`, `survey.py` ve `blacklist.py` — Güvenlik ve İzolasyon

- **Kayıt (`POST /auth/register`):** E-posta `strip().lower()` ile normalleştirilir; mevcutsa `409 Conflict` döner.
- **Giriş (`POST /auth/login`):** Kullanıcı yoksa veya parola yanlışsa **aynı** `401` mesajı (`"E-posta adresi veya parola hatalı."`) döner — bu sayede saldırgan hangi e-postanın sistemde kayıtlı olduğunu (user enumeration) anlayamaz.
- **Kara Liste İzolasyonu (`DELETE /blacklist/{item_id}`):** Sorguda mutlaka `BlacklistItem.user_id == current_user.id` koşulu vardır. Başka bir kullanıcının kaydını silmeye çalışan kullanıcıya `403` yerine `404` dönülerek kaydın varlığı dahi sızdırılmaz (IDOR koruması).
- **Tekilleştirme (`POST /blacklist`):** Aynı `(user_id, ingredient_id, recipe_id, allergen_tag)` kaydı zaten varsa mükerrer satır oluşturmak yerine mevcut kaydı döndürür.

---

## 5. Yapay Zeka Katmanı A: Deterministik Kural ve Alerjen Kalkanı (`backend/app/ai/rules.py`)

**Temel Mimari İlke:** *Yapay zeka (ML/LLM) olasılıksaldır ve hata yapabilir; alerji ise insan sağlığıdır ve %0 hata toleransına sahiptir.* Bu nedenle `rules.py` hiçbir makine öğrenmesi içermez, tamamen **deterministiktir** ve öneri motorunda her zaman **ilk kapı** olarak çalışır.

### 5.1 Satır Satır Çalışma Mekanizması

1. **Alerjen Eşanlamlı Genişletmesi (`ALLERGEN_SYNONYMS`, satır 12–25):**
   - Kullanıcı yalnızca `"kuruyemiş"` dediğinde `{kuruyemis, fistik, ceviz, findik, badem}` kümesi otomatik genişletilir.
   - `"laktoz"` ↔ `"süt"`, `"balık"` ↔ `"deniz_ürünü"`, `"susam"` ↔ `"tahin"` eşlemeleri yapılır.
2. **Kara Liste Kontrolü (`recipe_violates_blacklist`, satır 75–110):**
   - Tarif ID'si doğrudan yasaklı mı?
   - Yasaklı herhangi bir kelime (en az 3 harfli) tarif başlığında (`title_canon.split()`) geçiyor mu?
   - Tarifin **zorunlu VEYA opsiyonel** herhangi bir malzemesi (`for ri in recipe.recipe_ingredients`) yasaklı ID, isim veya alerjen etiketiyle kesişiyor mu?
   - **Kritik detay:** Bu kontrol, `is_pantry_staple` (temel kiler) kontrolünden **önce** yapılır. Yani kullanıcı `Patates` veya `Kuru Soğan` gibi varsayılan temel kiler malzemelerinden birini kara listeye eklerse, o malzemeyi içeren tüm tarifler kesin olarak elenir.
3. **Günlük Kısa Ad Eşleme (`INGREDIENT_ALIASES`, satır 114–129):**
   - Kullanıcı `"biber"` yazarsa `"yesil biber"`, `"salça"` yazarsa `"domates salcasi"`, `"kaşar"` yazarsa `"kasar peyniri"` ile otomatik eşleştirilir.
4. **Mod 1 ve Mod 2 Kuralları (`filter_candidate_recipes`, satır 141–252):**
   - Her malzeme için önce `is_optional` ve `is_staple` (`ing.is_pantry_staple` veya `settings.pantry_staples_list`) kontrol edilir.
   - Zorunlu temel-kiler-dışı malzemelerden elimizde olmayanlar `missing_details` listesine eklenir ve `cost_estimator` (paket bazlı market fiyatı) ile maliyeti hesaplanır.
   - **Mod 1:** `missing_count == 0` olmayan her tarif elenir (0 ₺ ek masraf).
   - **Mod 2:** `1 <= missing_count <= 2` şartı aranır VE `budget_tl` verilmişse `total_missing_cost <= budget_tl` koşulu zorunlu tutulur.
   - Kapsama oranı: `coverage_ratio = (mandatory_non_staple_count - missing_count) / max(mandatory_non_staple_count, 1)`.

---

## 6. Yapay Zeka Katmanı B1 & B2: HuggingFace Veri Seti, Duygu Sınıflandırıcı ve Sıralama Motoru (Ali Efe Ayhan)

### 6.1 Gerçek Veri Seti Entegrasyonu (`ml/data/dataset_loader.py`)

Projenin tüm yapay zeka modelleri HuggingFace üzerindeki açık lisanslı (MIT) **`104bit/turkish-recipe-dataset`** (`recipes_groq_cleaned.json`) veri setiyle eğitilmiştir:
- **Toplam hacim:** **3.320 yapılandırılmış Türkçe yemek tarifi**, **40.611 pişirme adımı** (Ana Yemek: 1.256, Tatlı: 832, Salata: 337, Çorba: 293, Kahvaltı: 285, Atıştırmalık: 264, İçecek: 36, Turşu: 17).
- `map_to_app_category`: Veri setindeki ham kategorileri uygulamanın 7 kanonik kategorisine (`Ana Yemek`, `Tatlı`, `Salata & Meze`, `Çorba`, `Kahvaltı & Pratik`, `Atıştırmalık`, `Makarna & Pilav`) eşler.
- `estimate_total_time_min`: Hazırlık + pişirme sürelerini `[5, 180]` dk aralığında normalize eder; eksikse zorluk derecesinden (`kolay=20`, `orta=35`, `zor=60`) kestirir.

### 6.2 B1 — Duygu Sınıflandırıcı (`ml/mood/train_mood_classifier.py`)

- **Etiketleme (`assign_mood_label`):** Her tarifin başlığı (1.6x ağırlık), kategorisi, malzeme listesi, toplam süresi, zorluk seviyesi ve pişirme yöntemi (`izgara`, `fırın`, `tava`, `haşlama`) birlikte puanlanarak 5 ruh haline (`mutlu`, `uzgun`, `stresli`, `yorgun`, `enerjik`) atanır. Ayrıca 20 çekirdek referans tarif (`SEED_ANCHORS`) eklenerek toplam **3.340 örnek** (`ml/mood/labels.csv`) oluşturulur.
- **Sınıf Dağılımı:** `mutlu`: 1.159 · `uzgun`: 626 · `stresli`: 565 · `yorgun`: 545 · `enerjik`: 445.
- **Model Hattı (`Pipeline`):**
  - `TfidfVectorizer(ngram_range=(1, 2), max_features=12000, min_df=2, sublinear_tf=True)`: Hem tekli kelimeleri (`"mercimek"`) hem ikili öbekleri (`"mercimek çorbası"`, `"ton balığı"`) yakalar. `sublinear_tf=True` (`1 + log(tf)`) tekrarlayan kelimelerin baskınlaşmasını önler; `min_df=2` yazım hatalı nadir gürültüyü eler.
  - `LogisticRegression(max_iter=1500, C=2.5, class_weight="balanced", random_state=42)`: `class_weight="balanced"` sayesinde `mutlu` (1.159) sınıfı `enerjik` (445) sınıfını ezmez; çok sınıflı olasılık tahmini (`predict_proba`) sağlar.
- **Test Sonuçları (%80 eğitim / %20 katmanlı test — `ml/models/mood_metrics.json`):**
  - **Macro F1 = 0.8163** (hedef ≥ 0.70 başarıyla aşıldı).
  - Sınıf bazlı F1: `enerjik`: **0.9080** · `mutlu`: **0.8798** · `uzgun`: **0.8254** · `yorgun`: **0.7354** · `stresli`: **0.7330**.

### 6.3 B2 — Sıralama (Ranking) Modeli (`ml/ranker/train_ranker.py`)

- **Gerçek Senaryo Üretimi (`_build_real_ranking_scenarios`):** Rastgele sayılar yerine 3.320 gerçek tariften **250 senaryo × 8 aday = 2.000 gerçek tarif-senaryo çifti** (`ml/ranker/ranking_labels.csv`) üretilir. Her adayın `mood_match_score` değeri doğrudan eğitilmiş `mood_clf.joblib` modelinden alınır.
- **5 Özellikli Vektör ve Öğrenilen Önem Ağırlıkları:**
  1. `coverage_ratio` (**0.6340**): Evdeki malzeme kapsama oranı
  2. `mood_match_score` (**0.1772**): B1 duygu uyum olasılığı
  3. `normalized_missing_cost` (**0.1342**): Eksik maliyet / bütçe oranı
  4. `survey_affinity_score` (**0.0493**): Kullanıcının anket tercihi uyumu
  5. `normalized_prep_time` (**0.0052**): Hazırlık süresi / 60 dk
- **Model:** `GradientBoostingRegressor(n_estimators=180, learning_rate=0.05, max_depth=3, subsample=0.85)` → `ml/models/ranker.joblib`.
- **Sonuçlar (200 eğitim / 50 test senaryosu — `ml/models/ranker_metrics.json`):** **NDCG@5 = 0.9966**, **Precision@5 = 1.0000**.

### 6.4 Canlı Çıkarım ve Anket Füzyonu (`backend/app/ai/ranker.py`)

- **Vektörleştirilmiş Toplu Çıkarım (satır 131–145):** Aday döngüsü içinde her tarif için tek tek `predict_proba` çağırmak yerine tüm aday metinleri tek bir listede `self.mood_clf.predict_proba(docs)` ile topluca hesaplanır (CPU maliyetini dramatik azaltır).
- **Hibrit Duygu Skoru (satır 152–159):** `mood_s = 0.65 * db_s + 0.35 * clf_s`. Veritabanı etiketi varsa B1 ML olasılığıyla harmanlanır; yoksa doğrudan ML skoru kullanılır.
- **Çeşitlendirilmiş Anket Eşleştirici (`_recipe_matches_preference`, satır 78–112):** Anket seçenekleri (`"Fırın & Izgara"`, `"Zeytinyağlı & Sebze"`, `"15 Dakikada Pratik"`, `"Yüksek Protein & Fit"` vb.) hem kategori hem başlık hem de malzeme/süre özellikleriyle eşleştirilir; eşleşen kategori `+0.45`, seçilmeyen kategori `-0.25` etki eder.
- **Açıklanabilir Yapay Zeka (XAI, satır 201–218):** Her öneri kartına insan tarafından okunabilir gerekçe metni eklenir (ör. `"Evdeki malzemelerinizle eksiksiz yapılabilir • 'Enerjik' ruh halinize %89 uyumlu • 15 dk hazırlık"`).

---

## 7. Yapay Zeka Katmanı C: Adım Adım Pişirme Rehberi, Devre Kesici ve Güvenli LLM (Yunus Emre Çatakkaya)

### 7.1 LLM Talimat Veri Seti (`ml/llm/build_and_evaluate_llm.py`) ve QLoRA

- `104bit/turkish-recipe-dataset` (3.320 tarif) + `RECIPES_SEED` (26 tarif) = **3.346 tarif** üzerinden **tarif düzeyinde %90 / %10 ayrım** yapılır. Aynı tarifin adımları asla hem `train.jsonl` hem `test.jsonl` içinde yer almaz (sıfır veri sızıntısı).
- Çıktı: **15.139 eğitim** (`ml/llm/train.jsonl`) + **1.659 test** (`ml/llm/test.jsonl`) Türkçe talimat-yanıt çifti.
- `ml/llm/gemma_qlora_colab.ipynb` (Unsloth 4-bit QLoRA, `r=16`, `gemma-2-2b-it-bnb-4bit`) ve `ml/llm/Modelfile` (Ollama `temperature 0.3`, `top_p 0.85`, sistem kuralları) ile yerel GGUF dağıtımına hazırdır.

### 7.2 `backend/app/ai/llm_guide.py` — Kritik Mühendislik Çözümleri

1. **Windows `localhost` IPv6 Gecikme Tuzağı (satır 18–27):** Windows'ta `localhost` önce IPv6 (`::1`) dener ve bağlantı reddedilene kadar ~2–4.3 saniye bekler. `_get_normalized_ollama_url` `localhost`'u otomatik `127.0.0.1`'e çevirir.
2. **Milisaniye TCP Port Kontrolü + Devre Kesici (Circuit Breaker, satır 30–56 & 182–210):**
   - `socket.create_connection((host, port), timeout=0.15)` ile Ollama portu kapalıysa 150 ms içinde tespit edilir.
   - Port kapalı veya zaman aşımına uğrarsa `_ollama_unavailable_until = now + 60.0` (60 sn soğuma) ayarlanır; sonraki istekler ağa hiç çıkmadan ~0 ms'de yerel akıllı yedeğe düşer.
3. **Çıktı Güvenlik Filtresi (`sanitize_llm_output`, satır 159–179):**
   - LLM yanıtı üretildikten sonra bile kullanıcının kara listesindeki herhangi bir malzeme veya alerjen metinde geçiyorsa yanıt **engellenir** ve güvenli yedek metin döndürülür (**%0,00 alerjen sızıntısı**).
4. **12 Kategorili Yerel Akıllı Türkçe Yedek (`_build_smart_contextual_answer`, satır 296–479):**
   - Ollama kurulu olmayan bilgisayarlarda dahi 12 soru türünü (güvenli ikame `SAFE_SUBSTITUTIONS` — alerjen kontrolü yaparak!, malzeme çıkarma, porsiyon/ölçü, sonraki/önceki adım, tuz/baharat, alerjen etiketleri, servis/saklama, pişirme süresi, ateş/fırın ayarı, kıvam/kesilme/topaklanma, kalori/zorluk, selamlama) aktif tarif ve adım bağlamında anında yanıtlar.

---

## 8. Canlı Market Fiyatları, ETL Veri Hattı ve Paket Bazlı Bütçe Motoru (Ahmet Yiğit Günay)

### 8.1 Canlı Çoklu Market Botu (`data_pipeline/market/market_bots.py`)

- **`fetch_live_market_prices`:** Resmi açık veri API'si `https://api.marketfiyati.org.tr/api/v2/search` üzerinden veritabanındaki 46 malzemenin tamamı için **7 zincir marketin** (`A101 Kapıda`, `BİM`, `CarrefourSA Online`, `Hakmar Express`, `Migros Sanal Market`, `Tarım Kredi Kooperatif`, `ŞOK Market`) canlı fiyatlarını çeker.
- **İsabetli Arama Sözlüğü (`LIVE_SEARCH_QUERIES`):** `"Su"` → `"su 1.5 lt"`, `"Un"` → `"buğday unu 1 kg"`, `"Tereyağı"` → `"tereyağı 250 g"` gibi sorgularla ilgisiz sonuçlar önlenir.
- **Gürültü Filtresi (`exclude_words`):** Baharat harcı, bulyon, cips, bebek maması, deterjan gibi gıda-dışı veya işlenmiş alakasız ürünler otomatik elenir; her market için arama alaka sırası en yüksek gerçek ürün seçilir.
- **Çevrimdışı Yedek:** Ağ erişimi olmadığında veya `--live` verilmediğinde `SAMPLE_MIGROS_HTML` ve `SAMPLE_A101_HTML` ile testler sıfır ağ bağımlılığıyla çalışır.

### 8.2 Bulanık Eşleştirme (`fuzzy_matcher.py`) ve IQR Temizlik (`price_cleaner.py`)

- **`IngredientFuzzyMatcher`:** Önce `manual_overrides.json` elle düzeltme sözlüğüne bakar (%100 kesinlik), ardından `STOP_BRANDS` (marka ve sıfatlar: `pinar`, `sutas`, `dogal`, `ekonomik` vb.) ve gramajları temizleyip tam alt-dize, olmazsa **RapidFuzz `token_set_ratio`** (`threshold=68.0`) ile eşleştirir.
- **`clean_and_normalize_prices`:** RegEx (`UNIT_REGEX`) ile `500 g → 0.5 kg`, `200 ml → 0.2 l` birim normalizasyonu yapar; 4+ örnekli gruplarda **IQR (`[Q1 - 1.5 × IQR, Q3 + 1.5 × IQR]`)** ile hatalı/aşırı uç fiyatları temizler.

### 8.3 Uçtan Uca ETL ve `--live` DB Senkronizasyonu (`data_pipeline/run_pipeline.py`)

```powershell
.\.venv\Scripts\python.exe data_pipeline\run_pipeline.py --live
```

Bu komut çalıştırıldığında:
1. 7 zincir marketten canlı ürünler çekilir (son canlı koşuda **256 canlı ürün kaydı**, **45 malzeme**).
2. Yeni marketler `markets` tablosuna eklenir, ilgili malzemelerin `market_products` kayıtları taze fiyatlarla güncellenir.
3. `refresh_ingredient_prices(db)` çağrılarak IQR temizlikli `ingredient_prices` tablosu yenilenir.

### 8.4 Paket Bazlı Bütçe Motoru (`backend/app/services/budget.py`) ve Ürün Adı Araması (`routers/market.py`)

- **`estimate_single_ingredient_cost` (satır 153–195):**
  - En ucuz market paketini bulur (`best = min(offers, key=lambda o: o.price)`).
  - Paket büyüklüğünü standart birimde hesaplar: `pkg_std_qty = best.price / best.normalized_unit_price`.
  - Gerekli tam paket sayısını yukarı yuvarlar: `packs_needed = max(1, math.ceil((norm_qty / pkg_std_qty) - 1e-6))`.
  - Maliyet: `est_cost = round(packs_needed * best.price, 2)`.
  - **Neden bu yaklaşım?** Tarif 1 yemek kaşığı tereyağı istese bile marketten 250 g paket almak zorundasınız; bu nedenle maliyet yapay olarak 5.70 ₺ değil gerçek paket fiyatı (89.30 ₺) olarak hesaplanır.
- **`search_market_prices` (`routers/market.py`, satır 70–98):** Arama yalnızca `ing.name` ve `ing.canonical` üzerinde yapılır; `raw_name` (market/marka adı içeren) ve `category` alanları dışarıda bırakıldığı için `"süt"` arandığında yalnızca **Süt** gelir, `"migros"` arandığında alakasız ürünler listelenmez.

---

## 9. FastAPI Uygulama Yaşam Döngüsü ve REST API Uç Nokta Kataloğu

### 9.1 `backend/app/main.py` — Satır Satır Analiz

- `lifespan` (satır 49–53): FastAPI'nin modern yaşam döngüsü bağlam yöneticisidir (eski `@app.on_event("startup")` yerine). Sunucu açılırken sırasıyla `Base.metadata.create_all`, `vw_ingredient_price_summary` görünümü, `seed_database_if_empty` ve `ranker_engine.load_models()` çalıştırılır.
- **Çift Prefix Kaydı (satır 75–84):** Tüm router'lar hem kök yola (`/auth/login`) hem de `/api/v1` altına (`/api/v1/auth/login`) bağlanır; böylece gelecekte API sürümlemesine geçerken geriye dönük uyumluluk korunur.
- `CORSMiddleware`: Flutter Web / mobil emülatör / yerel tarayıcı isteklerinin CORS engeline takılmadan çalışmasını sağlar.
- `/health`: Hem sunucunun canlılığını hem de `mood_clf.joblib` ve `ranker.joblib` modellerinin belleğe başarıyla yüklendiğini raporlar (`vs_host` başlatıcısı sunucunun hazır olduğunu bu uç noktadan anlar).

### 9.2 Tüm REST API Uç Noktaları

| Method | Uç Nokta | Yetki | Sorumlu | İşlev |
|---|---|---|---|---|
| `GET` | `/health` | Açık | Sistem | Sunucu ve ML model sağlık durumu |
| `POST` | `/auth/register` | Açık | Onur | Yeni kullanıcı kaydı + JWT üretimi |
| `POST` | `/auth/login` | Açık | Onur | E-posta/parola doğrulama + JWT |
| `GET` | `/users/me` | JWT | Onur | Aktif kullanıcı profili, anket & kara liste sayıları |
| `GET` | `/survey/questions` | Açık | Onur | 5 ruh hali için çeşitlendirilmiş anket soruları |
| `GET` / `POST` | `/survey` | JWT | Onur | Kullanıcının anket tercihlerini okuma / kaydetme |
| `GET` / `POST` / `DELETE` | `/blacklist` · `/blacklist/{id}` | JWT | Onur | Kara liste & alerjen yönetimi (kullanıcı izoleli) |
| `GET` | `/market/ingredients` | Açık | Ahmet | 46 malzeme ve güncel market teklifleri |
| `GET` | `/market/search?q=...` | Açık | Ahmet | Yalnızca ürün adına göre market fiyat araması |
| `GET` | `/market/ingredients/{id}/price` | Açık | Ahmet | Tekil malzeme market fiyat detayı |
| `POST` | `/budget/estimate` | Açık | Ahmet | Paket bazlı sepet maliyeti ve bütçe kontrolü |
| `POST` | `/recommendations` | JWT | Ali Efe | A) Kural Filtresi → Maliyet → B) ML Sıralama (Top-K) |
| `POST` | `/recommendations/{log_id}/feedback` | JWT | Ali Efe | 1–5 yıldız öneri geri bildirimi kaydı |
| `GET` | `/recommendations/metrics` | Açık | Ali Efe | B1, B2 ve C model metrik JSON'ları |
| `GET` | `/recipes` · `/recipes/{id}` | Açık | Yunus | Tarif kataloğu arama ve tam tarif detayı |
| `POST` | `/cooking-sessions` | JWT | Yunus | İnteraktif adım adım pişirme oturumu başlatma |
| `POST` | `/cooking-sessions/{id}/next` · `/prev` | JWT | Yunus | Sonraki / önceki adıma geçiş ve tamamlama |
| `POST` | `/cooking-sessions/{id}/ask` | JWT | Yunus | Aktif adım bağlamında alerjen korumalı soru-cevap |

---

## 10. İstemci Katmanı: Mobil Web (`backend/app/web/`) ve Flutter 3 (`mobile/`)

### 10.1 Mobil Web Uygulaması (`index.html`, `styles.css`, `app.js`)

İki sütunlu modern bir masaüstü çalışma alanı sunar: solda **telefon çerçeveli etkileşimli mobil uygulama**, sağda **canlı ML metrikleri ve gerçek zamanlı REST API istek/yanıt denetçisi** (`apiLogStream`).

**Öne Çıkan UX Özellikleri:**
- **İlk Kayıt Adım Adım Anket Sihirbazı (`#screen-onboarding-survey`):** Yeni kayıt olan kullanıcıya 5 soru tek tek ayrı ekranlarda, ilerleme çubuğu ve yukarıdan aşağıya dikey seçim kartlarıyla (`.onboarding-opt-list`) sunulur; kayıt sonrası Profil sekmesindeki toplu düzenleme ekranı ise ayrı ve bağımsız kalır.
- **Birleşik 125+ Malzemeli Kara Liste Seçicisi (`#blTargetSelect`):** Üstte 9 alerjen grubu, altında temel kiler dahil (`Soğan`, `Kuru Soğan`, `Taze Soğan`, `Sarımsak`, `Patates`, `Zeytinyağı`, baharatlar, sebzeler, kuruyemişler) 125 malzeme A'dan Z'ye tek listede sunulur.
- **Mutfak Odak Modu (`#activeSessionPanel`):**
  - Ekran geçişlerinde `scrollScreenToTop()` ile sayfa her zaman en üstten açılır.
  - Serbest metin kutusu yerine 6 sabit hızlı ipucu butonu (`.q-chip`) bulunur.
  - Son adımda ileri butonu **"Bitir ✓"** olur; tıklandığında oturum tamamlanır ve aktif tarif paneli ekrandan temizlenir.
- **Dinamik ML Metrik Paneli (`loadMlMetrics`):** `/recommendations/metrics` ucundan gerçek veri seti büyüklüklerini (`3340 tarif`, `2000 örnek`, `15139 örnek`) ve güncel skorları (`0.8163`, `0.9966`, `4.84/5`) canlı okur.

### 10.2 Flutter 3 Mobil Uygulaması (`mobile/lib/`)

- **Durum Yönetimi (`flutter_riverpod`):** `authTokenProvider` ve `dioClientProvider` ile reaktif, derleme zamanı güvenli bağımlılık yönetimi sağlar (`Provider` / `Bloc`'a kıyasla daha az boilerplate).
- **Ağ Katmanı (`core/api_client.dart`):** `Dio` + `InterceptorsWrapper` her isteğe otomatik `Authorization: Bearer <token>` başlığını ekler; Android emülatör için `http://10.0.2.2:8000` varsayılanını kullanır.
- **Yönlendirme (`core/app_router.dart`):** `go_router` ile bildirimsel rota ağacı (`/auth`, `/survey`, `/blacklist`, `/recommendations`, `/market`, `/recipes/:id`, `/cooking/:recipeId`) ve token durumuna göre otomatik başlangıç rotası yönetilir.

---

## 11. Visual Studio Orkestratörü (`vs_host/Program.cs`) ve Otomatik Test Güvencesi (`pytest`)

### 11.1 `vs_host/Program.cs` — Tek Tıkla (F5) Çalıştırma Mimarisi

1. `FindRepoRoot()`: `TarifimCepte.sln` dosyasını üst dizinlerde arayarak çalışma dizini bağımsızlığını sağlar.
2. Otomatik kurulum: `.venv` yoksa sistem Python'u ile oluşturur ve `backend/requirements.txt` paketlerini kurar.
3. Otomatik model kontrolü: `mood_clf.joblib` veya `ranker.joblib` eksikse sırasıyla B1, B2 ve C eğitim betiklerini çalıştırır.
4. Profil yönlendirmesi: `--run-tests` ile `pytest`, `--run-flutter-tests` ile `flutter test`, varsayılan modda `uvicorn app.main:app --host 127.0.0.1 --port 8000` sürecini UTF-8 ortam değişkenleriyle başlatır.
5. Sağlık kontrolü (`WaitForServerReadyAsync`): `/health` 200 dönene kadar bekler, ardından tarayıcıda `/app` ve `/docs` sekmelerini açar; çıkışta (`ProcessExit` / `Ctrl+C`) Uvicorn alt sürecini temiz sonlandırır.

### 11.2 Otomatik Test Paketi (`backend/tests/` — 23 / 23 Test)

| Test Dosyası | Test Sayısı | Kapsam |
|---|---|---|
| `test_rules_safety.py` | **18** | Doğrudan malzeme/tarif kara listesi, yer fıstığı/kuruyemiş/laktoz/gluten/balık/susam eşanlamlı genişletme, opsiyonel alerjen sızıntı testi (%0 sızıntı), Mod 1 (`eksik==0`), Mod 2 (`1..2 eksik` + bütçe sınırı), temel kiler otomatik varsayımı, Türkçe büyük/küçük harf & aksan duyarsızlığı, geçersiz mod hatası |
| `test_api_vertical_slices.py` | **5** | 4 ekip üyesinin uçtan uca API dikey dilimleri (Auth/Anket/Kara Liste IDOR izolasyonu · Market/Bütçe/ETL · Öneri Mod 1/2 & Feedback · Tarif/Pişirme Oturumu & Alerjen Kalkanı) + AI gecikme/devre kesici/kara liste tekilleştirme testi |

---

## 12. Kurulum, Çalıştırma, Yeniden Eğitim ve Bakım Komutları Hızlı Başvuru Kartı

### Projeyi Başlatma
- **Visual Studio 2026:** `TarifimCepte.sln` dosyasını açıp **F5**'e basın.
- **Terminalden:**
  ```powershell
  dotnet run --project vs_host\TarifimCepte.VisualStudioHost.csproj
  ```
- **Web Arayüzü:** `http://127.0.0.1:8000/app` · **Swagger API:** `http://127.0.0.1:8000/docs`
- **Demo Hesabı:** `demo@tarifimcepte.com` / `Demo1234!`

### 7 Zincir Marketten Canlı Fiyat Çekme ve Veritabanını Güncelleme
```powershell
.\.venv\Scripts\python.exe data_pipeline\run_pipeline.py --live
```

### Yapay Zeka Modellerini HuggingFace Veri Setiyle Yeniden Eğitme
```powershell
.\.venv\Scripts\python.exe ml\mood\train_mood_classifier.py
.\.venv\Scripts\python.exe ml\ranker\train_ranker.py
.\.venv\Scripts\python.exe ml\llm\build_and_evaluate_llm.py
```

### Tüm Testleri Çalıştırma
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```
