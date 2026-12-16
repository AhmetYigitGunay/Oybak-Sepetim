"""Yunus Emre Çatakkaya — C) Adım Adım Anlatan Dil Modeli (Ollama + Devre Kesici + Alerjen Filtresi + Akıllı Yedek)"""
import socket
import time
from typing import List, Optional, Tuple
from urllib.parse import urlparse
import httpx

from app.config import settings
from app.models.recipe import Recipe, RecipeStep
from app.models.user import BlacklistItem
from app.services.budget import canonicalize_tr

# Devre kesici (Circuit Breaker): Ollama erişilemezse her istekte TCP zaman aşımına takılmayı önler
_ollama_unavailable_until: float = 0.0
_http_client: Optional[httpx.Client] = None


def _get_normalized_ollama_url() -> Tuple[str, str, int]:
    raw_url = settings.ollama_base_url.rstrip("/")
    parsed = urlparse(raw_url)
    host = parsed.hostname or "127.0.0.1"
    # Windows'ta 'localhost' IPv6 (::1) + IPv4 (127.0.0.1) çift TCP beklemesi (~4.3 sn) yapar
    if host == "localhost":
        host = "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 11434)
    scheme = parsed.scheme or "http"
    return f"{scheme}://{host}:{port}", host, port


def _is_ollama_port_open(host: str, port: int) -> bool:
    """Milisaniye düzeyinde TCP port kontrolü (kapalıysa ~150 ms yerine anında tespit eder)."""
    try:
        with socket.create_connection((host, port), timeout=settings.ollama_connect_timeout_seconds):
            return True
    except OSError:
        return False


def _get_http_client() -> httpx.Client:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.Client(
            timeout=httpx.Timeout(
                connect=settings.ollama_connect_timeout_seconds,
                read=settings.ollama_timeout_seconds,
                write=1.0,
                pool=1.0,
            )
        )
    return _http_client


def reset_ollama_circuit_breaker() -> None:
    """Testler veya yeniden bağlantı kontrolü için devre kesiciyi sıfırlar."""
    global _ollama_unavailable_until
    _ollama_unavailable_until = 0.0


SAFE_SUBSTITUTIONS = {
    "tereyagi": [
        ("zeytinyağı", set()),
        ("sıvı yağ", set()),
    ],
    "zeytinyagi": [
        ("ayçiçek veya mısırözü sıvı yağ", set()),
        ("tereyağı", {"sut", "laktoz"}),
    ],
    "sivi yag": [
        ("zeytinyağı", set()),
        ("tereyağı", {"sut", "laktoz"}),
    ],
    "sut": [
        ("ılık su veya bitkisel süt (badem/yulaf sütü)", set()),
        ("sulandırılmış yoğurt", {"sut", "laktoz"}),
    ],
    "yogurt": [
        ("birkaç damla limonlu ılık su sosu", set()),
        ("süzme yoğurt veya kefir", {"sut", "laktoz"}),
    ],
    "krema": [
        ("yarım su bardağı süt + 1 tatlı kaşığı un + 1 tatlı kaşığı yağ karışımı", {"sut", "laktoz", "gluten"}),
        ("makarna/yemek haşlama suyundan yarım kepçe + 1 yemek kaşığı zeytinyağı", set()),
    ],
    "yumurta": [
        ("tatlılarda yarım ezilmiş muz", set()),
        ("1 yemek kaşığı yoğurt", {"sut", "laktoz"}),
        ("1 yemek kaşığı un + 2 yemek kaşığı su (bağlayıcı olarak)", {"gluten"}),
    ],
    "domates salcasi": [
        ("2 adet rendelenmiş taze domates (suyunu çektirerek)", set()),
        ("biber salçası", set()),
    ],
    "salca": [
        ("rendelenmiş taze domates (kısık ateşte suyunu çektirerek)", set()),
    ],
    "un": [
        ("mısır nişastası veya pirinç unu (glütensiz kıvam için)", set()),
        ("galeta unu veya çekilmiş yulaf", {"gluten"}),
    ],
    "toz seker": [
        ("bal veya pekmez (pişirme sonunda eklersen besin değerini korur)", set()),
        ("ezilmiş olgun muz (tatlılarda)", set()),
    ],
    "seker": [
        ("bal veya hurma özü", set()),
    ],
    "bal": [
        ("pekmez veya toz şeker", set()),
    ],
    "kasar peyniri": [
        ("mozarella veya dil peyniri", {"sut", "laktoz"}),
        ("beyaz peynir (erimez ama güzel lezzet verir)", {"sut", "laktoz"}),
        ("üzeri için kavrulmuş ekmek kırıntısı (sütsüz)", {"gluten"}),
    ],
    "beyaz peynir": [
        ("lor peyniri veya çökelek", {"sut", "laktoz"}),
    ],
    "limon": [
        ("1 tatlı kaşığı elma veya üzüm sirkesi", set()),
        ("nar ekşisi (salatalarda)", set()),
    ],
    "sarimsak": [
        ("yarım çay kaşığı sarımsak tozu veya ince doğranmış taze soğan (istersen tamamen çıkarabilirsin)", set()),
    ],
    "sogan": [
        ("taze soğan veya pırasa beyazı (istersen atlayabilirsin)", set()),
    ],
    "bulgur": [
        ("pirinç veya kinoa", set()),
    ],
    "pirinc": [
        ("pilavlık bulgur", {"gluten"}),
        ("kinoa", set()),
    ],
    "tavuk": [
        ("hindi göğsü veya haşlanmış nohut/mantar (bitkisel alternatif)", set()),
    ],
    "kiyma": [
        ("haşlanmış yeşil mercimek veya ince kıyılmış mantar", set()),
    ],
}


def _collect_blocked_terms(blacklist_items: List[BlacklistItem]) -> Tuple[List[str], set]:
    blocked_words: List[str] = []
    blocked_allergens = set()
    for item in blacklist_items:
        if item.ingredient is not None:
            blocked_words.append(item.ingredient.name.lower())
            blocked_words.append(item.ingredient.canonical.lower())
            for tag in (item.ingredient.allergen_tags or []):
                blocked_allergens.add(canonicalize_tr(tag))
        if item.allergen_tag:
            blocked_words.append(item.allergen_tag.lower())
            blocked_allergens.add(canonicalize_tr(item.allergen_tag))
    return [w for w in set(blocked_words) if w], blocked_allergens


def sanitize_llm_output(
    text: str,
    blacklist_items: List[BlacklistItem],
    fallback_text: str,
) -> Tuple[str, bool]:
    """
    PDF Bölüm 3.2-C Güvenlik Kuralı:
    LLM yanıtı kara listedeki bir malzemeyi içerirse filtrelenir ve güvenli metne düşer.
    """
    blocked_words, _ = _collect_blocked_terms(blacklist_items)
    lower_txt = text.lower()
    norm_txt = canonicalize_tr(text)

    for bw in blocked_words:
        bw_canon = canonicalize_tr(bw)
        if (bw and bw in lower_txt) or (bw_canon and bw_canon in norm_txt.split()):
            safe_msg = (
                f"{fallback_text} (Not: Kara listenizdeki alerjen/istenmeyen malzeme güvenlik filtresiyle engellendi.)"
            )
            return safe_msg, True
    return text, False


def _call_ollama(prompt: str) -> Optional[str]:
    global _ollama_unavailable_until
    now = time.monotonic()
    if now < _ollama_unavailable_until:
        return None

    base_url, host, port = _get_normalized_ollama_url()
    if not _is_ollama_port_open(host, port):
        _ollama_unavailable_until = now + settings.ollama_circuit_breaker_cooldown_seconds
        return None

    url = f"{base_url}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    }
    try:
        resp = _get_http_client().post(url, json=payload)
        if resp.status_code == 200:
            data = resp.json()
            out = (data.get("response") or "").strip()
            if out:
                return out
    except Exception:
        _ollama_unavailable_until = now + settings.ollama_circuit_breaker_cooldown_seconds
        return None
    return None


def narrate_cooking_step(
    recipe: Recipe,
    step: RecipeStep,
    total_steps: int,
    blacklist_items: List[BlacklistItem],
) -> Tuple[str, str]:
    """
    Veritabanındaki onaylı adımı samimi ve sade bir dille anlatır.
    Dönüş: (friendly_narration, llm_source)
    """
    approved_ings = ", ".join(ri.ingredient.name for ri in recipe.recipe_ingredients if ri.ingredient)
    prompt = (
        f"Tarif: {recipe.title}\n"
        f"Onaylı Malzemeler: {approved_ings}\n"
        f"Adım {step.step_no}/{total_steps}: {step.instruction}\n"
        f"İpucu: {step.tip or 'Yok'}\n"
        "Bu adımı yeni malzeme uydurmadan samimi, kısa ve net Türkçe ile anlat."
    )

    timer_hint = ""
    if step.timer_sec:
        mins = max(1, round(step.timer_sec / 60))
        timer_hint = f" Bu aşama yaklaşık {mins} dakika sürecek; ekrandaki zamanlayıcıyı hemen başlatabilirsin."

    tip_hint = f" Şefin püf noktası: {step.tip}" if step.tip else ""
    local_narration = (
        f"Adım {step.step_no}/{total_steps}: {step.instruction}{timer_hint}{tip_hint}"
    )

    ollama_resp = _call_ollama(prompt)
    if ollama_resp:
        clean_text, _ = sanitize_llm_output(ollama_resp, blacklist_items, local_narration)
        return clean_text, "ollama"

    return local_narration, "local_smart_fallback"


def answer_cooking_question(
    recipe: Recipe,
    step: RecipeStep,
    question: str,
    blacklist_items: List[BlacklistItem],
) -> Tuple[str, bool, str]:
    """
    Kullanıcının 'soru sor' kutusundaki sorusunu aktif tarif ve adım bağlamında yanıtlar.
    Kara liste ihlali yapmaz. Dönüş: (answer, safety_filtered, llm_source)
    """
    approved_ings = ", ".join(ri.ingredient.name for ri in recipe.recipe_ingredients if ri.ingredient)
    blocked_words, blocked_allergens = _collect_blocked_terms(blacklist_items)

    q_canon = canonicalize_tr(question)

    # Eğer kullanıcı doğrudan kara listesindeki bir malzemeyi eklemeyi soruyorsa uyar
    for bw in blocked_words:
        bw_c = canonicalize_tr(bw)
        if bw_c and bw_c in q_canon.split():
            return (
                f"Dikkat: '{bw}' kara listenizde / alerjen profilinizde yer aldığı için bu tarifte kesinlikle kullanmamanızı öneriyoruz.",
                True,
                "safety_guard",
            )

    # Önce yerel güvenli bağlamsal yanıtı hazırla (hem fallback hem güvenlik referansı)
    local_answer = _build_smart_contextual_answer(recipe, step, q_canon, blocked_allergens)

    prompt = (
        f"Tarif: {recipe.title} ({recipe.servings} kişilik, {recipe.prep_min} dk)\n"
        f"Onaylı Malzemeler: {approved_ings}\n"
        f"Mevcut Adım ({step.step_no}): {step.instruction}\n"
        f"Yasaklı Malzemeler: {', '.join(blocked_words) if blocked_words else 'Yok'}\n"
        f"Kullanıcı Sorusu: {question}\n"
        "Yalnızca bu tarif bağlamında kısa, doğru ve güvenli Türkçe cevap ver."
    )

    ollama_resp = _call_ollama(prompt)
    if ollama_resp:
        safe_txt, filtered = sanitize_llm_output(ollama_resp, blacklist_items, local_answer)
        return safe_txt, filtered, "ollama"

    safe_local, filtered = sanitize_llm_output(local_answer, blacklist_items, step.instruction)
    return safe_local, filtered, "local_smart_fallback"


def _build_smart_contextual_answer(
    recipe: Recipe,
    step: RecipeStep,
    q_canon: str,
    blocked_allergens: set,
) -> str:
    steps_sorted = sorted(recipe.steps, key=lambda s: s.step_no)
    ing_list = [ri for ri in recipe.recipe_ingredients if ri.ingredient is not None]

    # 1. İkame / "X yerine ne kullanabilirim / X yoksa" soruları
    is_sub_q = any(k in q_canon for k in ("yerine", "yoksa", "olmazsa", "alternatif", "ikame"))
    if is_sub_q:
        for ing_key, options in SAFE_SUBSTITUTIONS.items():
            if ing_key in q_canon:
                for alt_text, alt_allergens in options:
                    if not alt_allergens.intersection(blocked_allergens):
                        return (
                            f"{recipe.title} tarifinin {step.step_no}. adımında '{ing_key}' yerine güvenle "
                            f"{alt_text} kullanabilirsin; kıvam ve lezzeti koruyacaktır."
                        )
        # Tarifin kendi malzemelerinden biri sorulduysa isteğe bağlı mı kontrol et
        for ri in ing_list:
            ic = canonicalize_tr(ri.ingredient.name)
            if ic and ic in q_canon:
                if ri.is_optional:
                    return (
                        f"{ri.ingredient.name} bu tarifte isteğe bağlıdır; elinde yoksa hiç eklemeden "
                        f"gönül rahatlığıyla devam edebilirsin."
                    )
                return (
                    f"{ri.ingredient.name} bu tarifin temel malzemelerinden biridir ({ri.quantity} {ri.unit}). "
                    f"Elinde yoksa miktarını azaltarak benzer dokudaki bir malzemeyle dengeleyebilirsin."
                )
        return (
            f"Hangi malzeme için alternatif aradığını yazarsan (ör. 'tereyağı yerine ne kullanabilirim?', "
            f"'süt yoksa ne olur?') kara listene göre en güvenli ikameyi önerebilirim."
        )

    # 2. "X koymasam / çıkarsam / atmasam olur mu?" soruları
    if any(k in q_canon for k in ("koymasam", "cikarsam", "atmasam", "kullanmasam", "eklemesem", "olmasa")):
        for ri in ing_list:
            ic = canonicalize_tr(ri.ingredient.name)
            if ic and any(tok in q_canon for tok in ic.split() if len(tok) >= 3):
                if ri.is_optional:
                    return (
                        f"Evet, {ri.ingredient.name} {recipe.title} tarifinde isteğe bağlıdır; "
                        f"koymasan da tarif gayet güzel olur."
                    )
                return (
                    f"{ri.ingredient.name} bu tarifin ana malzemelerindendir ({ri.quantity} {ri.unit}). "
                    f"Tamamen çıkarmak tadı ve kıvamı belirgin şekilde değiştirir; istersen yerine ne "
                    f"kullanabileceğini sorabilirsin."
                )

    # 3. Malzeme listesi veya belirli bir malzemenin ölçüsü ("kaç yumurta lazım?", "ne kadar süt?", "malzemeler neler?")
    matched_ings = [
        ri for ri in ing_list
        if any(tok in q_canon.split() for tok in canonicalize_tr(ri.ingredient.name).split() if len(tok) >= 3)
    ]
    asks_qty = any(k in q_canon for k in ("malzeme", "ne kadar", "kac", "lazim", "gerek", "olcu", "icinde ne var", "neler var"))
    if matched_ings and asks_qty:
        parts = [
            f"{ri.ingredient.name}: {ri.quantity:g} {ri.unit}" + (" (isteğe bağlı)" if ri.is_optional else "")
            for ri in matched_ings
        ]
        return f"{recipe.title} ({recipe.servings} kişilik) için sorduğun ölçü: " + ", ".join(parts) + "."
    if any(k in q_canon for k in ("malzeme", "icinde ne var", "neler var", "listesi")):
        full_list = ", ".join(
            f"{ri.ingredient.name} ({ri.quantity:g} {ri.unit})" for ri in ing_list
        )
        return f"{recipe.title} ({recipe.servings} kişilik) onaylı malzemeleri: {full_list}."

    # 4. Sonraki / önceki adım soruları
    if any(k in q_canon for k in ("sonraki", "bundan sonra", "siradaki")):
        if step.step_no < len(steps_sorted):
            nxt = steps_sorted[step.step_no]
            return f"Bir sonraki adım (Adım {nxt.step_no}/{len(steps_sorted)}): {nxt.instruction}"
        return f"Şu an son adımdasın ({step.step_no}/{len(steps_sorted)})! Bu aşamayı bitirince yemeğin servise hazır."

    if any(k in q_canon for k in ("onceki", "bir once")):
        if step.step_no > 1:
            prv = steps_sorted[step.step_no - 2]
            return f"Önceki adım (Adım {prv.step_no}/{len(steps_sorted)}): {prv.instruction}"
        return "Şu an ilk adımdasın, bundan önce bir adım bulunmuyor."

    # 5. Tuz, baharat ve yağ soruları (süre kontrolünden ÖNCE — ör. "Tuz ne zaman atılır?")
    if any(k in q_canon for k in ("tuz", "baharat", "karabiber", "pul biber", "kekik", "nane", "kimyon")):
        if recipe.category == "Çorba":
            return (
                "Yoğurtlu veya terbiyeli çorbalarda tuzu mutlaka kaynadıktan sonra en son ekle ki kesilmesin; "
                "baharatları ise servis öncesi az yağda kızdırıp gezdirebilirsin."
            )
        return (
            f"{recipe.title} için tuzu pişirmenin son aşamasına yakın azar azar ekleyip tadarak ayarlaman en güvenlisidir; "
            f"karabiber veya sevdiğin kuru baharatları ocaktan almadan 1–2 dakika önce katarsan aroması canlı kalır."
        )

    # 6. Alerjen / diyet soruları (DB'deki gerçek allergen_tags bilgisinden)
    if any(k in q_canon for k in ("alerjen", "gluten", "laktoz", "sut urun", "vegan", "vejetaryen")):
        all_tags = sorted({t for ri in ing_list for t in (ri.ingredient.allergen_tags or [])})
        if not all_tags:
            return f"{recipe.title} tarifindeki malzemelerde kayıtlı yaygın bir alerjen etiketi bulunmuyor."
        return (
            f"{recipe.title} tarifindeki kayıtlı alerjen etiketleri: {', '.join(all_tags)}. "
            f"Herhangi birine hassasiyetin varsa Profil → Kara Liste ekranından ekleyebilirsin."
        )

    # 7. Servis / yanına ne gider / saklama soruları ("yanina" kelimesi "yanma" ile çakışmasın diye önce kontrol edilir)
    if any(k in q_canon for k in ("yanina", "servis", "sakla", "buzdolabi", "kac gun", "isit", "dolap")):
        if any(k in q_canon for k in ("sakla", "buzdolabi", "kac gun", "isit", "dolap")):
            return (
                f"{recipe.title} oda sıcaklığına geldikten sonra kapaklı cam kapta buzdolabında 2–3 gün taze kalır. "
                f"Isıtırken kısık ateşte gerekirse 1–2 yemek kaşığı su ekleyerek kurumasını önleyebilirsin."
            )
        pairings = {
            "Çorba": "kızarmış ekmek küpleri, taze limon dilimi ve mevsim salatası",
            "Ana Yemek": "tane tane pirinç/bulgur pilavı, yoğurt veya cacık",
            "Makarna & Pilav": "mevsim salatası, yoğurt veya ayran",
            "Kahvaltı & Pratik": "taze söğüş domates-salatalık ve kızarmış ekmek",
            "Tatlı": "sade Türk kahvesi, şekersiz çay veya bir top sade dondurma",
            "Salata & Meze": "kızarmış tam buğday ekmeği veya ızgara protein",
        }
        pair = pairings.get(recipe.category, "mevsim salatası ve ayran")
        return f"{recipe.title} sıcak/taze servis edildiğinde yanında özellikle {pair} harika gider."

    # 8. Süre / dakika / ne kadar pişmeli soruları
    if any(k in q_canon for k in ("kac dk", "kac dakika", "ne kadar sure", "sure", "dakika", "ne kadar pis")):
        if step.timer_sec:
            mins = max(1, round(step.timer_sec / 60))
            return (
                f"Bu adım için önerilen süre yaklaşık {mins} dakika ({step.timer_sec} saniye). "
                f"Tarifin toplam hazırlık süresi ise {recipe.prep_min} dakikadır."
            )
        return (
            f"Bu adım ({step.step_no}. adım) ön hazırlık/birleştirme aşamasıdır; sabit bir sayaç gerekmez. "
            f"Tarifin toplam hazırlık süresi {recipe.prep_min} dakikadır."
        )

    # 9. Ateş / sıcaklık / fırın soruları
    if any(k in q_canon for k in ("ates", "derece", "firin", "kisik", "yuksek", "ocak", "sicaklik")):
        tip_part = f" Püf noktası: {step.tip}" if step.tip else ""
        return (
            f"{recipe.title} tarifinin {step.step_no}. adımında orta-kısık ve kontrollü ateş kullanmak "
            f"malzemelerin yanmadan, içten içe dengeli pişmesini sağlar.{tip_part}"
        )

    # 10. Kıvam / piştiğini nasıl anlarım / sorun giderme (kesilme, topaklanma, sulu/kuru kalma)
    if any(k in q_canon for k in ("kivam", "pistigini", "pisti mi", "nasil anlar", "kesil", "topak", "sulu", "kuru", "kati", "yandi", "yanar", "yanma")):
        if "kesil" in q_canon:
            return (
                "Sosun veya yoğurdun kesilmemesi için ocağı kısık tut, karışıma tencereden bir kepçe sıcak su ekleyip "
                "ılıştırarak yavaşça dök ve tuzu en son ekle."
            )
        if "topak" in q_canon:
            return (
                "Topaklanma oluşursa ocağı kısıp tel çırpıcıyla hızlıca çırpabilir veya pürüzsüzleştirmek için "
                "el blenderından kısa süre geçirebilirsin."
            )
        tip_hint = f" Bu adımdaki püf noktası: {step.tip}" if step.tip else ""
        return (
            f"Piştiğini anlamak için malzemelerin dokusunu çatalla veya kaşıkla kontrol et; sos/su dengesi "
            f"çok koyulaştıysa 2–3 yemek kaşığı sıcak su ekleyebilir, sulu kaldıysa kapağı açık 2–3 dk daha çektirebilirsin.{tip_hint}"
        )

    # 11. Porsiyon / kaç kişilik / kalori / zorluk soruları
    if any(k in q_canon for k in ("kisi", "porsiyon", "kalori", "besin", "zor", "kolay")):
        return (
            f"{recipe.title} tarifi {recipe.servings} kişilik, '{recipe.difficulty}' seviyesindedir ve "
            f"porsiyon başına yaklaşık {recipe.calories} kcal içerir. Kişi sayısına göre ölçüleri orantılı ölçekleyebilirsin."
        )

    # 12. Selamlama veya genel/anlaşılamayan soru — adımı körü körüne tekrarlamak yerine yönlendirici cevap ver
    if any(k in q_canon for k in ("merhaba", "selam", "nasilsin", "tesekkur", "sag ol", "eyvallah")):
        return (
            f"Merhaba! {recipe.title} tarifinin {step.step_no}. adımında yanındayım. "
            f"Malzeme ölçüleri, ikame önerisi, pişirme süresi, ateş ayarı veya kıvam hakkında dilediğini sorabilirsin."
        )

    tip_info = f" (Bu adımın püf noktası: {step.tip})" if step.tip else ""
    return (
        f"'{recipe.title}' tarifinin {step.step_no}. adımı için sorunu biraz daha netleştirebilir misin? "
        f"Örneğin 'malzemeler neler?', 'tereyağı yerine ne kullanabilirim?', 'piştiğini nasıl anlarım?' veya "
        f"'sonraki adım ne?' gibi soruları doğrudan yanıtlayabilirim.{tip_info}"
    )
