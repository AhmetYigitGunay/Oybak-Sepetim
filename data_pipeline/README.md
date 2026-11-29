# Çevrimdışı Veri & ETL Hattı (`data_pipeline/`)

**Sorumlular:** Ahmet Yiğit Günay (Market Botları, Fiyat Temizleme, Eşleştirme, Zamanlayıcı) · Yunus Emre Çatakkaya (Tarif Botları & Ayrıştırıcı)

## Bileşenler
- `market/market_bots.py`: En az 2 farklı e-marketten (Migros Sanal Market & A101 Kapıda) ürün adı, fiyat, gramaj ve tarih bilgisini toplar; erişim engeli durumunda çevrimdışı HTML/CSV yedeğine düşer.
- `clean/price_cleaner.py`: Pandas ve NumPy kullanarak gramajları standart birimlere (`₺/kg`, `₺/l`, `₺/adet`) dönüştürür ve **IQR (Çeyrekler Açıklığı)** yöntemiyle aykırı fiyatları temizler.
- `match/fuzzy_matcher.py` & `manual_overrides.json`: `rapidfuzz` (`token_set_ratio`) ve elle düzeltme tablosu ile market ürün adlarını (`"Pınar Tam Yağlı Süt 1 L"`) standart malzemeye (`"sut"`) bağlar.
- `recipes/recipe_parser.py`: Tarif sayfalarından başlık, porsiyon, hazırlık süresi, malzeme miktarı/birimi ve adım sürelerini ayrıştırır.
- `run_pipeline.py`: Tüm ETL adımlarını uçtan uca çalıştırır.

## Çalıştırma
```powershell
..\.venv\Scripts\python.exe data_pipeline\run_pipeline.py
```

## Haftalık Zamanlama
`.github/workflows/weekly_market_etl.yml` içindeki GitHub Actions `cron` işi (`0 4 * * 1` — her Pazartesi 04:00 UTC) veri hattını otomatik çalıştırır.
