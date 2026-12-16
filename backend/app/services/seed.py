"""Zengin Türkçe Başlangıç (Seed) Veri Seti — Yunus Emre, Ahmet, Ali Efe, Onur"""
from datetime import datetime, timezone
from typing import Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_log import RecipeMoodTag
from app.models.market import Market, MarketProduct
from app.models.recipe import Ingredient, Recipe, RecipeIngredient, RecipeStep
from app.models.user import BlacklistItem, SurveyAnswer, SurveyQuestion, User
from app.security import hash_password
from app.services.budget import canonicalize_tr, refresh_ingredient_prices


# (Ad, Kategori, Standart Birim, Alerjen Etiketleri, Temel Kiler mi, Baz Birim Fiyat ₺, Örnek Paket Bilgisi)
INGREDIENTS_DATA: List[Tuple[str, str, str, List[str], bool, float, str, float]] = [
    ("Su", "Temel Kiler", "l", [], True, 8.0, "1.5 L", 12.0),
    ("Tuz", "Temel Kiler", "kg", [], True, 24.0, "750 g", 18.0),
    ("Sıvı Yağ", "Temel Kiler", "l", [], True, 78.0, "1 L", 78.0),
    ("Karabiber", "Temel Kiler", "kg", [], True, 480.0, "50 g", 24.0),
    ("Zeytinyağı", "Temel Kiler", "l", [], True, 290.0, "500 ml", 145.0),
    ("Tereyağı", "Süt Ürünleri", "kg", ["laktoz", "süt"], False, 380.0, "250 g", 95.0),
    ("Süt", "Süt Ürünleri", "l", ["laktoz", "süt"], False, 38.0, "1 L", 38.0),
    ("Yoğurt", "Süt Ürünleri", "kg", ["laktoz", "süt"], False, 56.0, "1 kg", 56.0),
    ("Beyaz Peynir", "Süt Ürünleri", "kg", ["laktoz", "süt"], False, 240.0, "500 g", 120.0),
    ("Kaşar Peyniri", "Süt Ürünleri", "kg", ["laktoz", "süt"], False, 290.0, "400 g", 116.0),
    ("Krema", "Süt Ürünleri", "l", ["laktoz", "süt"], False, 195.0, "200 ml", 39.0),
    ("Yumurta", "Kahvaltılık", "adet", ["yumurta"], False, 5.2, "15 adet", 78.0),
    ("Domates", "Sebze", "kg", [], False, 42.0, "1 kg", 42.0),
    ("Yeşil Biber", "Sebze", "kg", [], False, 48.0, "500 g", 24.0),
    ("Kuru Soğan", "Sebze", "kg", [], True, 22.0, "1 kg", 22.0),
    ("Sarımsak", "Sebze", "kg", [], True, 180.0, "250 g", 45.0),
    ("Patates", "Sebze", "kg", [], True, 24.0, "1 kg", 24.0),
    ("Salatalık", "Sebze", "kg", [], False, 38.0, "1 kg", 38.0),
    ("Limon", "Meyve & Sebze", "adet", [], False, 6.5, "4 adet", 26.0),
    ("Ispanak", "Sebze", "kg", [], False, 46.0, "500 g", 23.0),
    ("Mantar", "Sebze", "kg", [], False, 130.0, "400 g", 52.0),
    ("Patlıcan", "Sebze", "kg", [], False, 44.0, "1 kg", 44.0),
    ("Havuç", "Sebze", "kg", [], False, 28.0, "500 g", 14.0),
    ("Maydanoz", "Sebze", "adet", [], False, 15.0, "1 demet", 15.0),
    ("Muz", "Meyve & Sebze", "kg", [], False, 68.0, "1 kg", 68.0),
    ("Tavuk Göğsü", "Et & Tavuk", "kg", [], False, 195.0, "500 g", 97.5),
    ("Dana Kıyma", "Et & Tavuk", "kg", [], False, 490.0, "400 g", 196.0),
    ("Sucuk", "Et & Tavuk", "kg", [], False, 520.0, "200 g", 104.0),
    ("Ton Balığı", "Deniz Ürünleri", "kg", ["balık", "deniz_ürünü"], False, 420.0, "160 g", 67.2),
    ("Makarna", "Bakliyat & Tahıl", "kg", ["gluten"], False, 46.0, "500 g", 23.0),
    ("Pirinç", "Bakliyat & Tahıl", "kg", [], False, 74.0, "1 kg", 74.0),
    ("Kırmızı Mercimek", "Bakliyat & Tahıl", "kg", [], False, 64.0, "1 kg", 64.0),
    ("Bulgur", "Bakliyat & Tahıl", "kg", ["gluten"], False, 42.0, "1 kg", 42.0),
    ("Nohut", "Bakliyat & Tahıl", "kg", [], False, 78.0, "1 kg", 78.0),
    ("Yulaf Ezmesi", "Bakliyat & Tahıl", "kg", ["gluten"], False, 84.0, "500 g", 42.0),
    ("Un", "Bakliyat & Tahıl", "kg", ["gluten"], False, 34.0, "1 kg", 34.0),
    ("Ekmek", "Fırın", "adet", ["gluten"], False, 12.5, "1 adet", 12.5),
    ("Domates Salçası", "Temel Kiler", "kg", [], True, 68.0, "830 g", 56.4),
    ("Toz Şeker", "Temel Kiler", "kg", [], True, 40.0, "1 kg", 40.0),
    ("Kakao", "Tatlı & Pasta", "kg", [], False, 360.0, "100 g", 36.0),
    ("Bitter Çikolata", "Tatlı & Pasta", "kg", ["laktoz", "süt", "soya"], False, 550.0, "80 g", 44.0),
    ("Bal", "Kahvaltılık", "kg", [], False, 320.0, "460 g", 147.2),
    ("Ceviz İçi", "Kuruyemiş", "kg", ["kuruyemiş", "ceviz"], False, 480.0, "150 g", 72.0),
    ("Yer Fıstığı", "Kuruyemiş", "kg", ["kuruyemiş", "fıstık"], False, 220.0, "200 g", 44.0),
    ("Tahin", "Kahvaltılık", "kg", ["susam"], False, 230.0, "300 g", 69.0),
    ("Konserve Mısır", "Sebze", "kg", [], False, 140.0, "200 g", 28.0),
]


BRANDS_BY_MARKET = {
    "Migros Sanal Market": ("Migros", 1.03),
    "A101 Kapıda": ("Birşah / Yöremce", 0.94),
    "CarrefourSA Online": ("Carrefour", 1.01),
}


SURVEY_QUESTIONS = [
    (
        "happy_food",
        "mutlu",
        "😊 Keyfin yerindeyken sofrada seni en çok ne mutlu eder?",
        [
            "Ev Yemekleri & Ana Yemek",
            "Fırın & Izgara",
            "Makarna & Pilav",
            "Zeytinyağlı & Sebze",
            "Tatlı & Pasta",
            "Salata & Meze",
            "Hamur İşi & Börek",
        ],
        1,
    ),
    (
        "sad_food",
        "uzgun",
        "🫂 Moralin düşükken içini ısıtan konfor lezzetlerin neler?",
        [
            "Sıcak Çorba",
            "Çikolatalı & Sütlü Tatlı",
            "Kremalı & Soslu Makarna",
            "Ev Yemekleri & Ana Yemek",
            "Fırından Sıcak Atıştırmalık",
            "Sıcak Kahvaltılık",
        ],
        2,
    ),
    (
        "stressed_food",
        "stresli",
        "⚡ Yoğun ve stresli bir günde mutfakta ne ararsın?",
        [
            "15 Dakikada Pratik",
            "Çıtır Atıştırmalık",
            "Hamur İşi & Börek",
            "Çikolatalı & Sütlü Tatlı",
            "Sıcak Çorba",
            "Tek Tava Lezzetler",
        ],
        3,
    ),
    (
        "tired_food",
        "yorgun",
        "😴 Çok yorgun olduğunda minimum zahmetle ne yaparsın?",
        [
            "Tek Tava Lezzetler",
            "15 Dakikada Pratik",
            "Sıcak Kahvaltılık",
            "Kremalı & Soslu Makarna",
            "Sıcak Çorba",
            "Hafif Salata & Kase",
        ],
        4,
    ),
    (
        "energetic_food",
        "enerjik",
        "💪 Enerjik ve zinde hissederken tercihin hangileri olur?",
        [
            "Yüksek Protein & Fit",
            "Hafif Salata & Kase",
            "Zeytinyağlı & Sebze",
            "Fırın & Izgara",
            "Sıcak Kahvaltılık",
            "Sağlıklı Atıştırmalık",
        ],
        5,
    ),
]


RECIPES_SEED = [
    {
        "title": "Klasik Menemen",
        "category": "Kahvaltı & Pratik",
        "description": "Sulu domates, yeşil biber ve yumurtanın tereyağıyla buluştuğu en sevilen pratik Türk lezzeti.",
        "servings": 2, "prep_min": 15, "difficulty": "Kolay", "calories": 290, "emoji": "🍳",
        "moods": {"mutlu": 0.85, "yorgun": 0.92, "stresli": 0.78, "uzgun": 0.72, "enerjik": 0.65},
        "ingredients": [
            ("Yumurta", 3, "adet", False),
            ("Domates", 0.35, "kg", False),
            ("Yeşil Biber", 0.1, "kg", False),
            ("Tereyağı", 20, "g", False),
        ],
        "steps": [
            (1, "Yeşil biberleri ince halkalar halinde doğrayın, domateslerin kabuklarını soyup küp küp kesin.", None, "Domateslerin sulu olması menemeni lezzetlendirir."),
            (2, "Tavada tereyağını eritin ve yeşil biberleri yumuşayana kadar kavurun.", 180, "Biberleri yakmadan orta ateşte soteleyin."),
            (3, "Doğranmış domatesleri ve bir tutam tuzu ekleyip suyunu hafif çekene kadar pişirin.", 300, "Tavayı kapağı kapalı tutarsanız domatesler daha çabuk özleşir."),
            (4, "Yumurtaları kırıp hafifçe karıştırın, istediğiniz kıvama gelince ocaktan alın.", 120, "Çok kurutmadan ocaktan almak kıvamını korur."),
        ],
    },
    {
        "title": "Süzme Kırmızı Mercimek Çorbası",
        "category": "Çorba",
        "description": "İçinizi ısıtan, kadife kıvamlı geleneksel kırmızı mercimek çorbası.",
        "servings": 4, "prep_min": 30, "difficulty": "Kolay", "calories": 220, "emoji": "🥣",
        "moods": {"uzgun": 0.94, "yorgun": 0.90, "stresli": 0.85, "mutlu": 0.65, "enerjik": 0.60},
        "ingredients": [
            ("Kırmızı Mercimek", 0.2, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Havuç", 1, "adet", False),
            ("Patates", 1, "adet", False),
            ("Tereyağı", 20, "g", True),
            ("Limon", 1, "adet", True),
        ],
        "steps": [
            (1, "Mercimeği bol suyla yıkayıp süzün. Soğan, patates ve havucu iri küpler halinde doğrayın.", None, "Mercimeğin nişastası berraklaşana kadar yıkayın."),
            (2, "Tencerede az sıvı yağ ile soğan ve havucu soteleyin.", 180, "Soğanların kokusu çıkana kadar çevirin."),
            (3, "Mercimek, patates, tuz ve 5 su bardağı sıcak su ekleyip sebzeler yumuşayana dek kaynatın.", 1200, "Kısık ateşte kapağı aralıklı tutun."),
            (4, "Pürüzsüz kıvam alana kadar ezici veya blenderdan geçirin; üzerine kızdırılmış tereyağı gezdirin.", 60, "Servis ederken limon dilimi ekleyin."),
        ],
    },
    {
        "title": "Kremalı Mantarlı Makarna",
        "category": "Makarna & Pilav",
        "description": "Restoran kalitesinde yoğun soslu, sarımsaklı ve mantarlı pratik makarna.",
        "servings": 2, "prep_min": 22, "difficulty": "Kolay", "calories": 540, "emoji": "🍝",
        "moods": {"uzgun": 0.92, "mutlu": 0.88, "stresli": 0.80, "yorgun": 0.74, "enerjik": 0.55},
        "ingredients": [
            ("Makarna", 0.25, "kg", False),
            ("Mantar", 0.25, "kg", False),
            ("Krema", 0.2, "l", False),
            ("Sarımsak", 2, "diş", False),
            ("Kaşar Peyniri", 50, "g", True),
        ],
        "steps": [
            (1, "Geniş bir tencerede tuzlu su kaynatıp makarnayı diri (al dente) kalacak şekilde haşlayın.", 540, "Haşlama suyundan yarım çay bardağı ayırın."),
            (2, "Mantarları dilimleyin, ezilmiş sarımsakla birlikte yüksek ateşte suyunu çekene kadar soteleyin.", 300, "Mantarları yıkamak yerine nemli bezle silerseniz kararmaz."),
            (3, "Sıvı kremayı ve karabiberi ekleyip kısık ateşte koyulaşana kadar tıngırdatın.", 180, "Kremayı kaynatıp kesilmemesine dikkat edin."),
            (4, "Süzülen makarnayı sosla harmanlayın, dilerseniz rendelenmiş kaşar peyniriyle servis edin.", 60, "Ayırdığınız makarna suyu sosu ipeksi yapar."),
        ],
    },
    {
        "title": "Sebzeli Tavuk Sote",
        "category": "Ana Yemek",
        "description": "Yüksek proteinli, renkli biber ve domateslerle sulu kalmış nefis tavuk sote.",
        "servings": 3, "prep_min": 25, "difficulty": "Kolay", "calories": 360, "emoji": "🍗",
        "moods": {"enerjik": 0.93, "mutlu": 0.86, "yorgun": 0.75, "stresli": 0.70, "uzgun": 0.65},
        "ingredients": [
            ("Tavuk Göğsü", 0.4, "kg", False),
            ("Yeşil Biber", 0.15, "kg", False),
            ("Domates", 0.25, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Domates Salçası", 1, "yemek kaşığı", False),
        ],
        "steps": [
            (1, "Tavuk göğsünü kuşbaşı doğrayın; soğan, biber ve domatesleri yemeklik hazırlayın.", None, "Tavukları eşit boyda kesmek dengeli pişmesini sağlar."),
            (2, "Kızgın tavada tavukları suyunu salıp çekene kadar yüksek ateşte mühürleyin.", 420, "İlk 3 dakika tavuğu karıştırmayın ki suyu içinde kalsın."),
            (3, "Soğan ve biberleri ekleyip kavurun, ardından salçayı ilave edin.", 240, "Salçanın çiğ kokusu çıkana kadar kavurun."),
            (4, "Domatesleri, tuzu ve karabiberi ekleyip kısık ateşte özleşene kadar pişirin.", 420, "Yanında pilav veya yoğurtla harika gider."),
        ],
    },
    {
        "title": "Akışkan Çikolatalı Fincan Sufle",
        "category": "Tatlı",
        "description": "Fırın gerektirmeden tencerede 10 dakikada hazırlanan yoğun çikolatalı mutluluk tatlısı.",
        "servings": 2, "prep_min": 15, "difficulty": "Kolay", "calories": 430, "emoji": "🍫",
        "moods": {"uzgun": 0.97, "stresli": 0.92, "mutlu": 0.90, "yorgun": 0.76, "enerjik": 0.58},
        "ingredients": [
            ("Yumurta", 2, "adet", False),
            ("Toz Şeker", 60, "g", False),
            ("Süt", 0.1, "l", False),
            ("Un", 80, "g", False),
            ("Kakao", 25, "g", False),
            ("Bitter Çikolata", 60, "g", False),
        ],
        "steps": [
            (1, "Yumurta ve toz şekeri köpük köpük olana kadar çırpın.", 180, "Oda sıcaklığındaki yumurta daha iyi kabarır."),
            (2, "Süt, sıvı yağ, un ve kakaoyu eleyerek ekleyip pürüzsüz bir kek harcı elde edin.", None, "Unu elemek topaklanmayı önler."),
            (3, "Yağlanmış ısıya dayanıklı fincanlara harcı paylaştırıp ortalarına bitter çikolata parçaları batırın.", None, "Fincanların üstünde 1 parmak kabarma payı bırakın."),
            (4, "Yarısına kadar kaynar su dolu tencerede kapağı kapalı şekilde tam kıvamında pişirin.", 480, "8 dakikayı aşmayın ki içi akışkan kalsın!"),
        ],
    },
    {
        "title": "Salçalı Ev Makarnası",
        "category": "Makarna & Pilav",
        "description": "Öğrenci evinin kurtarıcısı, tereyağlı ve bol salça soslu hızlı makarna.",
        "servings": 2, "prep_min": 15, "difficulty": "Kolay", "calories": 410, "emoji": "🍝",
        "moods": {"yorgun": 0.95, "stresli": 0.88, "uzgun": 0.82, "mutlu": 0.70, "enerjik": 0.62},
        "ingredients": [
            ("Makarna", 0.25, "kg", False),
            ("Domates Salçası", 2, "yemek kaşığı", False),
            ("Tereyağı", 20, "g", True),
            ("Yoğurt", 0.15, "kg", True),
        ],
        "steps": [
            (1, "Kaynayan tuzlu suda makarnayı yumuşayana kadar haşlayın.", 540, "Haşlama suyundan yarım su bardağı ayırın."),
            (2, "Ayrı tavada sıvı yağ veya tereyağı ile domates salçasını kokusu çıkana dek kavurun.", 120, "Ayırdığınız makarna suyunu ekleyip sosu açın."),
            (3, "Süzülen makarnayı sosla birleştirip 1 dakika çevirin.", 60, "Üzerine sarımsaklı veya sade yoğurt ekleyebilirsiniz."),
        ],
    },
    {
        "title": "Muzlu ve Ballı Yulaf Kasesi",
        "category": "Kahvaltı & Pratik",
        "description": "Güne enerjik başlatan lif deposu, rafine şekersiz pratik yulaf lapası.",
        "servings": 1, "prep_min": 10, "difficulty": "Kolay", "calories": 320, "emoji": "🥣",
        "moods": {"enerjik": 0.96, "mutlu": 0.84, "stresli": 0.75, "yorgun": 0.80, "uzgun": 0.68},
        "ingredients": [
            ("Yulaf Ezmesi", 60, "g", False),
            ("Süt", 0.2, "l", False),
            ("Muz", 1, "adet", False),
            ("Bal", 1, "tatlı kaşığı", True),
            ("Ceviz İçi", 20, "g", True),
        ],
        "steps": [
            (1, "Küçük sos tenceresine süt ve yulaf ezmesini alıp orta ateşte karıştırarak pişirin.", 240, "Kıvam aldığında ocağı kapatın."),
            (2, "Kaseye aldığınız yulafın üzerine dilimlenmiş muzları dizin.", None, "Muzun yarısını pişirirken ezerek de katabilirsiniz."),
            (3, "Bal gezdirip dilerseniz iri kırılmış cevizle servis edin.", None, "Sıcak veya ılık tüketebilirsiniz."),
        ],
    },
    {
        "title": "Ton Balıklı Akdeniz Salatası",
        "category": "Salata & Meze",
        "description": "Pişirme gerektirmeyen, bol proteinli ve ferah zeytinyağlı-limonlu salata.",
        "servings": 2, "prep_min": 10, "difficulty": "Kolay", "calories": 280, "emoji": "🥗",
        "moods": {"enerjik": 0.95, "yorgun": 0.86, "mutlu": 0.82, "stresli": 0.74, "uzgun": 0.55},
        "ingredients": [
            ("Ton Balığı", 0.16, "kg", False),
            ("Domates", 0.2, "kg", False),
            ("Salatalık", 0.2, "kg", False),
            ("Konserve Mısır", 0.1, "kg", True),
            ("Zeytinyağı", 2, "yemek kaşığı", False),
            ("Limon", 1, "adet", False),
        ],
        "steps": [
            (1, "Domates ve salatalıkları küp doğrayıp geniş bir salata kasesine alın.", None, "Sebzeleri servis öncesi doğrayın ki sulanmasın."),
            (2, "Süzülmüş ton balığını ve konserve mısırı kaseye ekleyin.", None, "Ton balığını çatalla çok ezmeden iri parçalar bırakın."),
            (3, "Zeytinyağı, taze sıkılmış limon suyu ve az tuzla soslayıp harmanlayın.", None, "Hemen taze olarak servis edin."),
        ],
    },
    {
        "title": "Patatesli Köy Yumurtası",
        "category": "Kahvaltı & Pratik",
        "description": "Küp kızarmış yumuşacık patateslerin yumurtayla buluştuğu doyurucu tava tarifi.",
        "servings": 2, "prep_min": 18, "difficulty": "Kolay", "calories": 340, "emoji": "🥔",
        "moods": {"yorgun": 0.90, "mutlu": 0.80, "uzgun": 0.78, "stresli": 0.76, "enerjik": 0.70},
        "ingredients": [
            ("Patates", 0.35, "kg", False),
            ("Yumurta", 3, "adet", False),
            ("Tereyağı", 15, "g", True),
        ],
        "steps": [
            (1, "Patatesleri soyup tavla zarı büyüklüğünde küp küp doğrayın.", None, "Küçük doğramak pişme süresini yarıya indirir."),
            (2, "Tavada az sıvı yağ ve tereyağı ile patatesleri altın rengi alana dek kızartın.", 600, "Kapağı kapatarak içinin yumuşamasını sağlayın."),
            (3, "Çırpılmış yumurtaları, tuzu ve karabiberi patateslerin üzerine gezdirip pişirin.", 120, "Sıcak ekmekle servis edin."),
        ],
    },
    {
        "title": "Sucuklu Kaşarlı Bazlama / Ekmek Tost",
        "category": "Atıştırmalık",
        "description": "Dışı çıtır, içi uzayan kaşar peynirli ve sucuklu hızlı sıcak sandviç.",
        "servings": 1, "prep_min": 8, "difficulty": "Kolay", "calories": 460, "emoji": "🥪",
        "moods": {"stresli": 0.90, "yorgun": 0.93, "uzgun": 0.84, "mutlu": 0.78, "enerjik": 0.65},
        "ingredients": [
            ("Ekmek", 1, "adet", False),
            ("Sucuk", 0.08, "kg", False),
            ("Kaşar Peyniri", 0.08, "kg", False),
            ("Tereyağı", 10, "g", True),
        ],
        "steps": [
            (1, "Sucukları ve kaşar peynirini ince dilimler halinde kesin.", None, "İnce dilim kaşar daha hızlı ve homojen erir."),
            (2, "Isıtılmış tavada veya tost makinesinde sucukları hafifçe pişirin.", 120, "Sucuğun kendi yağı ekmeğe lezzet verir."),
            (3, "Ekmeğin arasına sucuk ve kaşarları dizip peynir eriyene kadar bastırarak kızartın.", 180, "Dışına çok az tereyağı sürerseniz altın gibi kızarır."),
        ],
    },
    {
        "title": "Anne Usulü Köfte & Fırın Patates",
        "category": "Ana Yemek",
        "description": "Soğan ve baharatla yoğrulmuş sulu ızgara köfte ve yanında çıtır patates.",
        "servings": 3, "prep_min": 35, "difficulty": "Orta", "calories": 580, "emoji": "🥩",
        "moods": {"mutlu": 0.94, "uzgun": 0.85, "enerjik": 0.82, "stresli": 0.65, "yorgun": 0.50},
        "ingredients": [
            ("Dana Kıyma", 0.4, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Yumurta", 1, "adet", False),
            ("Ekmek", 0.5, "adet", False),
            ("Patates", 0.4, "kg", False),
        ],
        "steps": [
            (1, "Soğanı rendeleyin, ufalanmış ekmek içi, kıyma, yumurta, tuz ve karabiberle iyice yoğurun.", 300, "Köfte harcını ne kadar iyi yoğurursanız o kadar dağılmaz."),
            (2, "Patatesleri elma dilim doğrayıp az sıvı yağ ve tuzla harmanlayarak pişirmeye başlayın.", 900, "Tavada veya 200 derece fırında pişirebilirsiniz."),
            (3, "Köftelere yassı şekil verip kızgın tavada iki yüzünü de kızartın.", 480, "Köfteleri sık çevirmeden mühürleyin."),
        ],
    },
    {
        "title": "Sarımsaklı Yoğurtlu Mantı Makarna",
        "category": "Makarna & Pilav",
        "description": "Mantı lezzetini 15 dakikada yakalayan kıymalı soslu, sarımsaklı yoğurtlu makarna.",
        "servings": 2, "prep_min": 20, "difficulty": "Kolay", "calories": 490, "emoji": "🍲",
        "moods": {"uzgun": 0.93, "mutlu": 0.87, "yorgun": 0.82, "stresli": 0.80, "enerjik": 0.68},
        "ingredients": [
            ("Makarna", 0.25, "kg", False),
            ("Yoğurt", 0.25, "kg", False),
            ("Sarımsak", 2, "diş", False),
            ("Dana Kıyma", 0.15, "kg", True),
            ("Domates Salçası", 1, "yemek kaşığı", False),
        ],
        "steps": [
            (1, "Makarnayı kaynar tuzlu suda haşlayıp süzün ve ılımaya bırakın.", 540, "Çok sıcak makarnaya yoğurt eklerseniz yoğurt kesilebilir."),
            (2, "Ezilmiş sarımsağı yoğurt ve bir tutam tuz ile çırpın.", None, "Süzme ve normal yoğurdu karıştırmak harika kıvam verir."),
            (3, "Tavada sıvı yağda salçayı (ve varsa kıymayı) kavurup sos hazırlayın, yoğurtlu makarnanın üzerine gezdirin.", 240, "Sıcak sosu servis anında dökün."),
        ],
    },
    {
        "title": "Yayla Çorbası",
        "category": "Çorba",
        "description": "Pirinçli ve terbiyeli yoğurtlu, mideyi rahatlatan geleneksel çorba.",
        "servings": 4, "prep_min": 25, "difficulty": "Kolay", "calories": 195, "emoji": "🍵",
        "moods": {"uzgun": 0.90, "stresli": 0.91, "yorgun": 0.85, "mutlu": 0.68, "enerjik": 0.58},
        "ingredients": [
            ("Yoğurt", 0.3, "kg", False),
            ("Pirinç", 0.08, "kg", False),
            ("Yumurta", 1, "adet", False),
            ("Un", 1, "yemek kaşığı", False),
            ("Tereyağı", 15, "g", True),
        ],
        "steps": [
            (1, "Yıkanmış pirinci 4 su bardağı suda yumuşayana kadar haşlayın.", 600, "Pirinçler tamamen açılmalı."),
            (2, "Kasede yoğurt, yumurta sarısı ve unu pürüzsüz olana kadar çırpın; sıcak çorba suyundan ekleyip ılıştırın.", None, "Kesilmemesi için terbiyeyi mutlaka ılıştırın."),
            (3, "Terbiyeyi yavaşça tencereye döküp kaynayana kadar sürekli karıştırın, tuzunu en son atın.", 300, "Tuzu kaynadıktan sonra atmak yoğurdun kesilmesini önler."),
        ],
    },
    {
        "title": "Tane Tane Pirinç Pilavı",
        "category": "Makarna & Pilav",
        "description": "Tereyağı kokulu, tam ölçülü klasik Türk pirinç pilavı.",
        "servings": 3, "prep_min": 25, "difficulty": "Kolay", "calories": 310, "emoji": "🍚",
        "moods": {"mutlu": 0.80, "yorgun": 0.78, "uzgun": 0.74, "stresli": 0.72, "enerjik": 0.70},
        "ingredients": [
            ("Pirinç", 0.3, "kg", False),
            ("Tereyağı", 30, "g", False),
        ],
        "steps": [
            (1, "Pirinci ılık suda nişastası gidene kadar yıkayıp iyice süzün.", None, "İyi süzülmüş pirinç kavrulurken kırılmaz."),
            (2, "Tencerede tereyağı ve 1 kaşık sıvı yağı eritip pirinçler şeffaflaşana dek kavurun.", 300, "Pirinçler birbirine yapışmayı bırakınca hazır demektir."),
            (3, "Sıcak suyu ve tuzu ekleyip kısık ateşte suyunu çekene kadar pişirin, 10 dakika demlendirin.", 720, "Kapağın altına kağıt havlu koyarak demlendirin."),
        ],
    },
    {
        "title": "Etli / Sade Ev Usulü Nohut Yemeği",
        "category": "Ana Yemek",
        "description": "Lokum gibi pişmiş, tam kıvamında salçalı geleneksel nohut yemeği.",
        "servings": 4, "prep_min": 35, "difficulty": "Orta", "calories": 330, "emoji": "🥘",
        "moods": {"enerjik": 0.86, "mutlu": 0.83, "uzgun": 0.76, "yorgun": 0.65, "stresli": 0.62},
        "ingredients": [
            ("Nohut", 0.35, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Domates Salçası", 1.5, "yemek kaşığı", False),
            ("Yeşil Biber", 1, "adet", True),
        ],
        "steps": [
            (1, "Yemeklik doğranmış soğan ve yeşil biberi sıvı yağda pembeleşene dek kavurun.", 240, "Kısık ateşte kavurmak soğanı karamelize eder."),
            (2, "Domates salçasını ekleyip kokusu çıkana kadar çevirin.", 120, "İsterseniz bir çimdik kimyon ekleyebilirsiniz."),
            (3, "Önceden ıslatılmış/haşlanmış nohutları ve sıcak suyu ekleyip özleşene dek pişirin.", 1200, "Üzerini 2 parmak geçecek kadar sıcak su idealdir."),
        ],
    },
    {
        "title": "Ispanaklı Yumurta",
        "category": "Ana Yemek",
        "description": "Demir ve vitamin deposu taze ıspanakların yumurta ile nefis uyumu.",
        "servings": 2, "prep_min": 18, "difficulty": "Kolay", "calories": 240, "emoji": "🥬",
        "moods": {"enerjik": 0.92, "yorgun": 0.84, "mutlu": 0.78, "stresli": 0.74, "uzgun": 0.64},
        "ingredients": [
            ("Ispanak", 0.4, "kg", False),
            ("Yumurta", 2, "adet", False),
            ("Sıvı Yağ", 2, "yemek kaşığı", False),
            ("Kuru Soğan", 1, "adet", True),
        ],
        "steps": [
            (1, "Ispanakları bol suda kumları gidene kadar yıkayıp iri doğrayın.", None, "Sirkeli suda 5 dakika bekletmek temizliği kolaylaştırır."),
            (2, "Yağda (varsa soğanla birlikte) ıspanakları soteleyip suyunu çekene dek pişirin.", 360, "Ispanak hızla hacim kaybedecektir."),
            (3, "Tavada küçük yuvalar açıp yumurtaları kırın, tuz ve karabiber serperek pişirin.", 180, "Yanında yoğurt ile servis edin."),
        ],
    },
    {
        "title": "Ispanaklı Kaşarlı Omlet",
        "category": "Kahvaltı & Pratik",
        "description": "Tereyağında sote edilmiş taze ıspanak ve uzayan kaşar peyniriyle 12 dakikada yüksek proteinli omlet.",
        "servings": 1, "prep_min": 12, "difficulty": "Kolay", "calories": 310, "emoji": "🍳",
        "moods": {"enerjik": 0.94, "yorgun": 0.91, "stresli": 0.80, "mutlu": 0.78, "uzgun": 0.66},
        "ingredients": [
            ("Ispanak", 0.15, "kg", False),
            ("Yumurta", 2, "adet", False),
            ("Kaşar Peyniri", 0.05, "kg", False),
            ("Tereyağı", 1, "yemek kaşığı", False),
        ],
        "steps": [
            (1, "Tereyağını tavada eritin ve doğranmış ıspanakları 2 dakika soteleyin.", 120, "Ispanaklar solunca fazla suyunu çektirin."),
            (2, "Çırpılmış yumurtaları ıspanakların üzerine döküp kısık ateşte pişirin.", 180, "Tavanın kapağını kapatırsanız içi daha dengeli pişer."),
            (3, "Üzerine rendelenmiş kaşar peyniri ekleyip ikiye katlayarak sıcak servis edin.", 60, "İsterseniz bir tutam pul biber ekleyebilirsiniz."),
        ],
    },
    {
        "title": "Ispanaklı Domatesli Kaşarlı Makarna",
        "category": "Makarna & Pilav",
        "description": "Taze ıspanak, domates sosu ve erimiş kaşar peyniriyle tek tencerede besleyici ve doyurucu makarna.",
        "servings": 2, "prep_min": 18, "difficulty": "Kolay", "calories": 430, "emoji": "🍝",
        "moods": {"yorgun": 0.89, "uzgun": 0.86, "mutlu": 0.84, "stresli": 0.82, "enerjik": 0.79},
        "ingredients": [
            ("Makarna", 0.25, "kg", False),
            ("Ispanak", 0.2, "kg", False),
            ("Domates", 2, "adet", False),
            ("Tereyağı", 1, "yemek kaşığı", False),
            ("Kaşar Peyniri", 0.06, "kg", True),
            ("Domates Salçası", 1, "yemek kaşığı", True),
        ],
        "steps": [
            (1, "Makarnayı kaynar tuzlu suda 9-10 dakika haşlayın ve haşlama suyundan yarım bardak ayırın.", 600, "Haşlama suyu sosun makarnaya tutunmasını sağlar."),
            (2, "Tereyağında küp doğranmış domatesleri (ve varsa salçayı) 3 dakika kavurup doğranmış ıspanakları ekleyin.", 240, "Ispanakları fazla öldürmeden 2 dakika çevirin."),
            (3, "Süzülen makarnayı ve rendelenmiş kaşar peynirini sosa ekleyip karıştırarak servis edin.", 120, "Sıcak servis edince kaşar harika uzar."),
        ],
    },
    {
        "title": "Biberli Mısırlı Ispanak Sote",
        "category": "Ana Yemek",
        "description": "Yeşil biber, domates ve tatlı mısırla zenginleştirilmiş pratik ve renkli ıspanak sote.",
        "servings": 2, "prep_min": 15, "difficulty": "Kolay", "calories": 225, "emoji": "🥗",
        "moods": {"enerjik": 0.93, "mutlu": 0.82, "yorgun": 0.85, "stresli": 0.77, "uzgun": 0.68},
        "ingredients": [
            ("Ispanak", 0.35, "kg", False),
            ("Yeşil Biber", 2, "adet", False),
            ("Domates", 1, "adet", False),
            ("Konserve Mısır", 0.1, "kg", False),
            ("Tereyağı", 1, "yemek kaşığı", False),
        ],
        "steps": [
            (1, "Tereyağında doğranmış yeşil biberleri 2 dakika soteleyin.", 120, "Biberler hafif yumuşayınca aroması ortaya çıkar."),
            (2, "Doğranmış domates ve ıspanakları tavaya ekleyip suyunu çekene kadar 6 dakika pişirin.", 360, "Orta ateşte kapağı açık pişirirseniz sulanmaz."),
            (3, "Süzülmüş konserve mısırı, tuz ve karabiberi ekleyip 2 dakika daha çevirerek servis edin.", 120, "Üzerine rendelenmiş kaşar serpebilirsiniz."),
        ],
    },
    {
        "title": "Karnıyarık (Az Yağlı Tava/Fırın)",
        "category": "Ana Yemek",
        "description": "Köz tadında yumuşacık patlıcanlar ve bol kıymalı domatesli iç harç.",
        "servings": 3, "prep_min": 40, "difficulty": "Orta", "calories": 420, "emoji": "🍆",
        "moods": {"mutlu": 0.95, "enerjik": 0.78, "uzgun": 0.75, "stresli": 0.55, "yorgun": 0.45},
        "ingredients": [
            ("Patlıcan", 0.5, "kg", False),
            ("Dana Kıyma", 0.25, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Domates", 0.25, "kg", False),
            ("Yeşil Biber", 2, "adet", False),
            ("Domates Salçası", 1, "yemek kaşığı", False),
            ("Sarımsak", 2, "diş", True),
        ],
        "steps": [
            (1, "Patlıcanları alacalı soyup fırça ile yağlayarak fırında veya kapaklı tavada yumuşatın.", 900, "Tuzlu suda bekletip kurulamak acısını alır."),
            (2, "Kıymayı soğan, sarımsak, doğranmış domates ve salçayla kavurarak iç harcı hazırlayın.", 480, "İnce kıyılmış maydanoz çok yakışır."),
            (3, "Patlıcanların ortasını açıp kıymalı harcı doldurun, salçalı su ile 15 dakika pişirin.", 900, "Üzerine biber ve domates dilimi koyun."),
        ],
    },
    {
        "title": "Beyaz Peynirli Maydanozlu Omlet",
        "category": "Kahvaltı & Pratik",
        "description": "5 dakikada hazır, yumuşacık dokulu protein dolu peynirli omlet.",
        "servings": 1, "prep_min": 8, "difficulty": "Kolay", "calories": 270, "emoji": "🧀",
        "moods": {"yorgun": 0.94, "enerjik": 0.85, "stresli": 0.82, "mutlu": 0.79, "uzgun": 0.68},
        "ingredients": [
            ("Yumurta", 2, "adet", False),
            ("Beyaz Peynir", 0.06, "kg", False),
            ("Maydanoz", 0.25, "adet", True),
            ("Tereyağı", 10, "g", False),
        ],
        "steps": [
            (1, "Yumurtaları bir kasede çırpın, ezilmiş beyaz peynir ve ince kıyılmış maydanozu katın.", None, "Peynir tuzluysa ekstra tuz eklemeyin."),
            (2, "Tavada tereyağını eritip köpürünce karışımı dökün.", 120, "Orta-kısık ateşte pişirin ki altı yanmasın."),
            (3, "Kenarları tutunca ikiye katlayıp sıcak servis edin.", 60, "Salatalık ve domates dilimleriyle tamamlayın."),
        ],
    },
    {
        "title": "Fırınsız Anne Sütlacı",
        "category": "Tatlı",
        "description": "Tam kıvamında süt ve pirinçle pişen hafif, geleneksel Türk sütlü tatlısı.",
        "servings": 4, "prep_min": 35, "difficulty": "Kolay", "calories": 295, "emoji": "🍮",
        "moods": {"uzgun": 0.92, "mutlu": 0.89, "stresli": 0.85, "yorgun": 0.70, "enerjik": 0.60},
        "ingredients": [
            ("Süt", 1.0, "l", False),
            ("Pirinç", 0.1, "kg", False),
            ("Toz Şeker", 0.18, "kg", False),
        ],
        "steps": [
            (1, "Yıkanmış pirinci 2 su bardağı su ile suyunu çekene kadar yumuşakça haşlayın.", 600, "Pirincin kendi nişastası kıvam verecektir."),
            (2, "Sütü ilave edip orta ateşte ara sıra karıştırarak kaynamaya bırakın.", 900, "Dibinin tutmaması için tahta kaşıkla karıştırın."),
            (3, "Toz şekeri ekleyip 5 dakika daha kaynatın ve kaselere paylaştırıp soğutun.", 300, "Soğuyunca kıvamı daha da koyulaşır."),
        ],
    },
    {
        "title": "Puf Pankek (Kahvaltılık Krep Kek)",
        "category": "Kahvaltı & Pratik",
        "description": "Bal ve muzla taçlanan yumuşacık sünger dokulu hafta sonu pankeki.",
        "servings": 2, "prep_min": 15, "difficulty": "Kolay", "calories": 370, "emoji": "🥞",
        "moods": {"mutlu": 0.96, "uzgun": 0.88, "enerjik": 0.80, "stresli": 0.77, "yorgun": 0.65},
        "ingredients": [
            ("Yumurta", 2, "adet", False),
            ("Süt", 0.2, "l", False),
            ("Un", 0.2, "kg", False),
            ("Toz Şeker", 30, "g", False),
            ("Bal", 2, "yemek kaşığı", True),
            ("Muz", 1, "adet", True),
        ],
        "steps": [
            (1, "Yumurta ve şekeri çırpın, süt ve unu ekleyip akışkan koyu bir hamur hazırlayın.", None, "Topak kalmaması için tel çırpıcı kullanın."),
            (2, "Yapışmaz tavayı çok az yağlayıp birer yemek kaşığı harç dökün.", 120, "Üzeri göz göz olunca çevirme vakti gelmiştir."),
            (3, "Diğer yüzünü de 1 dakika pişirip muz ve bal ile servis edin.", 60, "Orta ateşte pişirmek eşit renk sağlar."),
        ],
    },
    {
        "title": "Fıstıklı Çikolatalı Kurabiye",
        "category": "Tatlı",
        "description": "Kavrulmuş yer fıstığı ve bitter çikolata parçacıklı kıtır ev kurabiyesi.",
        "servings": 4, "prep_min": 25, "difficulty": "Kolay", "calories": 450, "emoji": "🍪",
        "moods": {"mutlu": 0.93, "uzgun": 0.91, "stresli": 0.86, "enerjik": 0.75, "yorgun": 0.60},
        "ingredients": [
            ("Tereyağı", 0.1, "kg", False),
            ("Yumurta", 1, "adet", False),
            ("Toz Şeker", 0.1, "kg", False),
            ("Un", 0.22, "kg", False),
            ("Yer Fıstığı", 0.08, "kg", False),
            ("Bitter Çikolata", 0.08, "kg", False),
        ],
        "steps": [
            (1, "Oda sıcaklığındaki tereyağı, şeker ve yumurtayı krema kıvamına gelene dek karıştırın.", None, "Tereyağı yumuşak olmalı, eritilmiş olmamalı."),
            (2, "Unu, iri kıyılmış yer fıstığını ve çikolata parçalarını ekleyip kurabiye hamuru toparlayın.", None, "Hamuru fazla yoğurmayın ki kıyır kalsın."),
            (3, "Ceviz büyüklüğünde parçalar dizip önceden ısıtılmış 180 derece fırında pişirin.", 720, "Kenarları hafif kızarınca çıkarın, soğudukça sertleşir."),
        ],
    },
    {
        "title": "Cevizli Tahinli Enerji Topları",
        "category": "Atıştırmalık",
        "description": "Pişirme gerektirmeyen, yulaf, tahin, bal ve cevizle hazırlanan sağlıklı atıştırmalık.",
        "servings": 2, "prep_min": 10, "difficulty": "Kolay", "calories": 310, "emoji": "⚡",
        "moods": {"enerjik": 0.97, "stresli": 0.85, "yorgun": 0.88, "mutlu": 0.82, "uzgun": 0.74},
        "ingredients": [
            ("Yulaf Ezmesi", 0.12, "kg", False),
            ("Tahin", 0.06, "kg", False),
            ("Bal", 0.04, "kg", False),
            ("Ceviz İçi", 0.05, "kg", False),
            ("Kakao", 10, "g", True),
        ],
        "steps": [
            (1, "Cevizleri bıçakla incecik kıyın ve yulaf ezmesiyle karıştırın.", None, "Hafif dişe dokunur ceviz parçaları lezzeti artırır."),
            (2, "Tahin, bal ve isteğe bağlı kakaoyu ekleyip şekil alacak kıvama gelene dek yoğurun.", None, "Harç kuru kalırsa 1 yemek kaşığı süt veya su ekleyebilirsiniz."),
            (3, "Ceviz büyüklüğünde toplar yuvarlayıp 10 dakika dinlendirin.", 600, "Kapaklı kapta buzdolabında 5 gün taze kalır."),
        ],
    },
    {
        "title": "Kaşarlı Domates Çorbası",
        "category": "Çorba",
        "description": "Taze domates ve kavrulmuş unla hazırlanan, üzeri uzayan kaşarlı sıcak çorba.",
        "servings": 3, "prep_min": 20, "difficulty": "Kolay", "calories": 210, "emoji": "🍅",
        "moods": {"uzgun": 0.91, "yorgun": 0.89, "stresli": 0.84, "mutlu": 0.75, "enerjik": 0.62},
        "ingredients": [
            ("Domates", 0.5, "kg", False),
            ("Un", 2, "yemek kaşığı", False),
            ("Tereyağı", 20, "g", False),
            ("Süt", 0.1, "l", False),
            ("Kaşar Peyniri", 50, "g", True),
        ],
        "steps": [
            (1, "Tereyağında unu kokusu çıkana kadar kısık ateşte kavurun.", 180, "Unun rengini çok karartmamaya özen gösterin."),
            (2, "Rendelenmiş domatesleri ekleyip 3 dakika kavurun, ardından sıcak suyu ilave edin.", 600, "Topaklanmaması için hızlıca çırpın."),
            (3, "Sütü ve tuzu ekleyip bir taşım kaynatın, kaselere alıp rendelenmiş kaşarla servis edin.", 180, "Kızarmış ekmek küpleri çok yakışır."),
        ],
    },
    {
        "title": "Zeytinyağlı Çoban Salata & Beyaz Peynir",
        "category": "Salata & Meze",
        "description": "Ferahlatıcı domates, salatalık, biber, soğan ve küp beyaz peynir kasesi.",
        "servings": 2, "prep_min": 10, "difficulty": "Kolay", "calories": 215, "emoji": "🥒",
        "moods": {"enerjik": 0.90, "yorgun": 0.87, "mutlu": 0.80, "stresli": 0.76, "uzgun": 0.56},
        "ingredients": [
            ("Domates", 0.25, "kg", False),
            ("Salatalık", 0.2, "kg", False),
            ("Yeşil Biber", 0.08, "kg", False),
            ("Zeytinyağı", 2, "yemek kaşığı", False),
            ("Limon", 1, "adet", False),
            ("Beyaz Peynir", 0.08, "kg", True),
        ],
        "steps": [
            (1, "Domates, salatalık ve yeşil biberi küçük küpler halinde doğrayın.", None, "Keskin bıçak kullanmak domatesin suyunu korur."),
            (2, "Zeytinyağı, limon suyu ve tuzu küçük bir kasede çırpıp salataya gezdirin.", None, "Sosu servis hemen öncesinde dökün."),
            (3, "Üzerine küp doğranmış beyaz peynir ekleyerek servis edin.", None, "Kızarmış tam buğday ekmeğiyle hafif bir öğün olur."),
        ],
    },
    {
        "title": "Sebzeli Bulgur Pilavı (Meyhane Pilavı)",
        "category": "Makarna & Pilav",
        "description": "Domates, biber ve soğanla pişen besleyici ve ekonomik Anadolu klasiği.",
        "servings": 3, "prep_min": 25, "difficulty": "Kolay", "calories": 295, "emoji": "🌾",
        "moods": {"mutlu": 0.84, "enerjik": 0.85, "yorgun": 0.82, "uzgun": 0.78, "stresli": 0.74},
        "ingredients": [
            ("Bulgur", 0.25, "kg", False),
            ("Domates", 0.2, "kg", False),
            ("Yeşil Biber", 0.1, "kg", False),
            ("Kuru Soğan", 1, "adet", False),
            ("Domates Salçası", 1, "yemek kaşığı", False),
            ("Tereyağı", 20, "g", True),
        ],
        "steps": [
            (1, "Doğranmış soğan ve yeşil biberi yağda yumuşayana kadar kavurun.", 240, "Tereyağı ve sıvı yağı karıştırabilirsiniz."),
            (2, "Salçayı ve küp domatesleri ekleyip birkaç dakika pişirin, yıkanmış bulguru katın.", 180, "Bulguru sosla 1-2 dakika çevirmek lezzetini katlar."),
            (3, "Sıcak suyu ve tuzu ekleyip kısık ateşte suyunu çekene dek pişirin, demlendirin.", 720, "Yanında soğuk ayran veya yoğurtla servis edin."),
        ],
    },
    {
        "title": "Tavuklu Nohutlu Pilav Üstü",
        "category": "Ana Yemek",
        "description": "Sokak lezzetlerinin yıldızı; tane tane pilav üzerinde didiklenmiş tavuk ve nohut.",
        "servings": 3, "prep_min": 35, "difficulty": "Orta", "calories": 480, "emoji": "🍛",
        "moods": {"mutlu": 0.92, "enerjik": 0.90, "uzgun": 0.84, "yorgun": 0.68, "stresli": 0.70},
        "ingredients": [
            ("Pirinç", 0.25, "kg", False),
            ("Tavuk Göğsü", 0.3, "kg", False),
            ("Nohut", 0.15, "kg", False),
            ("Tereyağı", 25, "g", False),
        ],
        "steps": [
            (1, "Tavuk göğsünü üzerini geçecek suda tuzla haşlayıp suyunu pilav için ayırın, tavuğu didikleyin.", 900, "Tavuk suyu pilava eşsiz bir lezzet katar."),
            (2, "Tereyağında yıkanmış pirinci kavurup haşlanmış nohut ve sıcak tavuk suyunu ekleyin.", 720, "1 ölçü pirince 1.5 ölçü sıcak tavuk suyu kullanın."),
            (3, "Demlenen pilavın üzerine didiklenmiş tavuk ve taze çekilmiş karabiber serperek servis edin.", 300, "Bol karabiber bu tarifin imzasıdır."),
        ],
    },
]


def _sync_survey_and_recipes(db: Session) -> None:
    """Mevcut veritabanında yeni anket başlık/kategorilerini ve eklenen çekirdek tarifleri eşitler."""
    changed = False
    for code, mood, text, opts, order in SURVEY_QUESTIONS:
        sq = db.query(SurveyQuestion).filter(SurveyQuestion.code == code).first()
        if sq is None:
            db.add(
                SurveyQuestion(
                    code=code,
                    mood=mood,
                    question_text=text,
                    options_json=opts,
                    display_order=order,
                )
            )
            changed = True
        elif sq.question_text != text or sq.options_json != opts or sq.display_order != order:
            sq.question_text = text
            sq.options_json = opts
            sq.display_order = order
            changed = True

    ing_by_name = {ing.name: ing for ing in db.query(Ingredient).all()}
    for name, _, _, _, is_staple, _, _, _ in INGREDIENTS_DATA:
        ing_obj = ing_by_name.get(name)
        if ing_obj is not None and bool(ing_obj.is_pantry_staple) != bool(is_staple):
            ing_obj.is_pantry_staple = is_staple
            changed = True

    existing_titles = {r.title for r in db.query(Recipe.title).all()}

    for r_data in RECIPES_SEED:
        if r_data["title"] in existing_titles:
            continue
        rec = Recipe(
            title=r_data["title"],
            category=r_data["category"],
            description=r_data["description"],
            servings=r_data["servings"],
            prep_min=r_data["prep_min"],
            difficulty=r_data["difficulty"],
            calories=r_data["calories"],
            image_emoji=r_data["emoji"],
        )
        db.add(rec)
        db.flush()
        for ing_name, qty, unit, is_opt in r_data["ingredients"]:
            ing_obj = ing_by_name.get(ing_name)
            if ing_obj:
                db.add(
                    RecipeIngredient(
                        recipe_id=rec.id,
                        ingredient_id=ing_obj.id,
                        quantity=qty,
                        unit=unit,
                        is_optional=is_opt,
                    )
                )
        for step_no, instr, timer_s, tip in r_data["steps"]:
            db.add(
                RecipeStep(
                    recipe_id=rec.id,
                    step_no=step_no,
                    instruction=instr,
                    timer_sec=timer_s,
                    tip=tip,
                )
            )
        for mood_key, m_score in r_data["moods"].items():
            db.add(RecipeMoodTag(recipe_id=rec.id, mood=mood_key, score=m_score))
        changed = True

    if changed:
        db.commit()


def seed_database_if_empty(db: Session) -> Dict[str, int]:
    """Veritabanı boşsa tüm başlangıç verilerini (kullanıcı, anket, malzeme, market, tarif) yükler."""
    existing_ing_count = db.query(Ingredient).count()
    if existing_ing_count > 0:
        _sync_survey_and_recipes(db)
        return {"seeded": 0, "ingredients": existing_ing_count, "recipes": db.query(Recipe).count()}

    now = datetime.now(timezone.utc)

    # 1. Anket Soruları (Onur)
    question_map: Dict[str, SurveyQuestion] = {}
    for code, mood, text, opts, order in SURVEY_QUESTIONS:
        sq = SurveyQuestion(
            code=code,
            mood=mood,
            question_text=text,
            options_json=opts,
            display_order=order,
        )
        db.add(sq)
        db.flush()
        question_map[mood] = sq

    # 2. Marketler (Ahmet)
    market_objs: Dict[str, Market] = {}
    market_urls = {
        "Migros Sanal Market": ("https://www.migros.com.tr", "🟠"),
        "A101 Kapıda": ("https://www.a101.com.tr", "🔵"),
        "CarrefourSA Online": ("https://www.carrefoursa.com", "🔴"),
    }
    for m_name, (m_url, badge) in market_urls.items():
        m = Market(name=m_name, base_url=m_url, logo_badge=badge)
        db.add(m)
        db.flush()
        market_objs[m_name] = m

    # 3. Malzemeler & Market Ürünleri (Yunus & Ahmet)
    ing_by_name: Dict[str, Ingredient] = {}
    for name, cat, std_unit, allergens, is_staple, base_unit_price, pkg_label, base_pkg_price in INGREDIENTS_DATA:
        canon = canonicalize_tr(name)
        ing = Ingredient(
            name=name,
            canonical=canon,
            category=cat,
            unit=std_unit,
            allergen_tags=allergens,
            is_pantry_staple=is_staple,
        )
        db.add(ing)
        db.flush()
        ing_by_name[name] = ing

        for m_name, (brand_prefix, mult) in BRANDS_BY_MARKET.items():
            pkg_p = round(base_pkg_price * mult, 2)
            norm_p = round(base_unit_price * mult, 2)
            mp = MarketProduct(
                market_id=market_objs[m_name].id,
                ingredient_id=ing.id,
                raw_name=f"{brand_prefix} {name} {pkg_label}",
                price=pkg_p,
                unit_size=pkg_label,
                normalized_unit_price=norm_p,
                normalized_unit=std_unit,
                match_confidence=0.96,
                scraped_at=now,
            )
            db.add(mp)

    db.flush()

    # 4. Tarifler, Tarif Malzemeleri, Adımlar ve Duygu Etiketleri (Yunus & Ali Efe)
    for r_data in RECIPES_SEED:
        recipe = Recipe(
            title=r_data["title"],
            category=r_data["category"],
            description=r_data["description"],
            servings=r_data["servings"],
            prep_min=r_data["prep_min"],
            difficulty=r_data["difficulty"],
            calories=r_data["calories"],
            image_emoji=r_data["emoji"],
            source_url="https://tarifimcepte.local/tarifler",
        )
        db.add(recipe)
        db.flush()

        for ing_name, qty, unit_str, is_opt in r_data["ingredients"]:
            ing_obj = ing_by_name[ing_name]
            db.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    ingredient_id=ing_obj.id,
                    quantity=float(qty),
                    unit=unit_str,
                    is_optional=is_opt,
                )
            )

        for step_no, instr, timer_s, tip_txt in r_data["steps"]:
            db.add(
                RecipeStep(
                    recipe_id=recipe.id,
                    step_no=step_no,
                    instruction=instr,
                    timer_sec=timer_s,
                    tip=tip_txt,
                )
            )

        for mood_key, m_score in r_data["moods"].items():
            db.add(
                RecipeMoodTag(
                    recipe_id=recipe.id,
                    mood=mood_key,
                    score=float(m_score),
                    source="el",
                )
            )

    # 5. Demo Ekip Kullanıcıları, Örnek Anket ve Örnek Kara Liste (Onur)
    pwd_hash = hash_password("Demo1234!")
    demo_users = [
        ("demo@tarifimcepte.com", "Ahmet Yiğit Günay (Demo)"),
        ("ahmet@tarifimcepte.com", "Ahmet Yiğit Günay"),
        ("aliefe@tarifimcepte.com", "Ali Efe Ayhan"),
        ("onur@tarifimcepte.com", "Onur Oybak"),
        ("yunus@tarifimcepte.com", "Yunus Emre Çatakkaya"),
    ]
    first_user = None
    for email, full_name in demo_users:
        u = User(email=email, password_hash=pwd_hash, full_name=full_name, created_at=now)
        db.add(u)
        db.flush()
        if first_user is None:
            first_user = u

    if first_user is not None:
        sample_prefs = {
            "mutlu": (["Ana Yemek", "Makarna & Pilav", "Tatlı"], []),
            "uzgun": (["Tatlı", "Çorba", "Makarna & Pilav"], ["Salata & Meze"]),
            "stresli": (["Kahvaltı & Pratik", "Atıştırmalık", "Tatlı"], []),
            "yorgun": (["Kahvaltı & Pratik", "Çorba", "Makarna & Pilav"], ["Ana Yemek"]),
            "enerjik": (["Salata & Meze", "Ana Yemek", "Kahvaltı & Pratik"], []),
        }
        for mood_k, (pref_cats, avoid_cats) in sample_prefs.items():
            sq = question_map[mood_k]
            db.add(
                SurveyAnswer(
                    user_id=first_user.id,
                    question_id=sq.id,
                    mood=mood_k,
                    answer_json={
                        "preferred_categories": pref_cats,
                        "avoid_categories": avoid_cats,
                        "notes": "Demo başlangıç profili",
                    },
                    updated_at=now,
                )
            )

        # Örnek alerji: Yer Fıstığı (Fıstıklı Çikolatalı Kurabiye tarifinin deterministik elenmesini gösterir)
        peanut = ing_by_name.get("Yer Fıstığı")
        if peanut:
            db.add(
                BlacklistItem(
                    user_id=first_user.id,
                    ingredient_id=peanut.id,
                    allergen_tag="fıstık",
                    reason="alerji",
                    created_at=now,
                )
            )

    db.commit()
    refresh_ingredient_prices(db)

    return {
        "seeded": 1,
        "ingredients": db.query(Ingredient).count(),
        "recipes": db.query(Recipe).count(),
        "market_products": db.query(MarketProduct).count(),
    }
