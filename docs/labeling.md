# TarifimCepte — Duygu Etiketleme Kılavuzu (`docs/labeling.md`)

**Sorumlular:** Ali Efe Ayhan & Onur Oybak · **Katılımcılar:** Tüm Ekip (~100+ tarif/kişi → 425 etiketli tarif)

## 1. Etiket Sınıf Listesi (Anketle Birebir Uyumlu)
Modelin (B1) ürettiği sınıflar ile açılış anketindeki (`survey_questions`) ruh hali kodları birebir aynıdır:

| Etiket Kodu | Görünen Ad | Etiketleme Ölçütü | Örnek Tarifler |
|---|---|---|---|
| `mutlu` | Mutlu | Paylaşımlık, özenli, kutlama veya hafta sonu keyif sofralarına uygun tarifler | Karnıyarık, Puf Pankek, Anne Köftesi, Tavuklu Nohutlu Pilav |
| `uzgun` | Üzgün | İç ısıtan çorbalar, yoğun çikolatalı/sütlü tatlılar ve konfor (comfort food) makarnalar | Fincan Sufle, Süzme Mercimek Çorbası, Kremalı Mantarlı Makarna, Anne Sütlacı |
| `stresli` | Stresli | Çok kısa sürede hazırlanan, çıtır/atıştırmalık veya çay yanı mola tarifleri | Sucuklu Kaşarlı Tost, Kıtır Kurabiye, Yulaf Bar |
| `yorgun` | Yorgun | Tek tava/tencere, en az bulaşık çıkaran, 5–15 dakikalık pratik öğünler | Menemen, Salçalı Makarna, Peynirli Omlet, Patatesli Yumurta |
| `enerjik` | Enerjik | Yüksek proteinli, vitamin/lif odaklı, spor öncesi/sonrası dengeli tarifler | Sebzeli Tavuk Sote, Ton Balıklı Akdeniz Salatası, Enerji Topları, Ispanaklı Yumurta |

## 2. Etiketleme Kuralları
1. Yalnızca tarif başlığına değil; **kategori, hazırlık süresi ve malzeme listesine** birlikte bakılır.
2. Hazırlık süresi 35 dakikayı aşan çok aşamalı tarifler `yorgun` olarak etiketlenmez.
3. Şerbetli/yoğun şekerli tatlılar `enerjik` yerine içeriğine göre `mutlu` veya `uzgun` olarak değerlendirilir.
4. Belirsiz durumlarda iki ekip üyesinin ortak kararı alınır ve `ml/mood/labels.csv` dosyasına kaydedilir.
