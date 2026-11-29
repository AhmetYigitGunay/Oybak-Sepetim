"""Yunus Emre Çatakkaya — C) Adım Adım Anlatan Dil Modeli (Ollama + Alerjen Filtresi + Akıllı Yedek)"""
from typing import List, Optional, Tuple
import httpx

from app.config import settings
from app.models.recipe import Recipe, RecipeStep
from app.models.user import BlacklistItem
from app.services.budget import canonicalize_tr


SAFE_SUBSTITUTIONS = {
    "tereyagi": [
        ("zeytinyağı", set()),
        ("sıvı yağ", set()),
    ],
    "sut": [
        ("ılık su (veya bitkisel süt)", set()),
        ("yoğurt suyu", {"sut", "laktoz"}),
    ],
    "yogurt": [
        ("limonlu az su ile açılmış sos", set()),
        ("süt ve birkaç damla limon", {"sut", "laktoz"}),
    ],
    "krema": [
        ("süt ve 1 tatlı kaşığı un karışımı", {"sut", "laktoz"}),
        ("haşlama suyundan yarım kepçe + zeytinyağı", set()),
    ],
    "yumurta": [
        ("1 yemek kaşığı yoğurt veya muz püresi (tatlılarda)", {"sut", "laktoz"}),
        ("1 yemek kaşığı un + 2 yemek kaşığı su (bağlayıcı olarak)", {"gluten"}),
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
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    }
    try:
        with httpx.Client(timeout=settings.ollama_timeout_seconds) as client:
            resp = client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                out = (data.get("response") or "").strip()
                if out:
                    return out
    except Exception:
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
    # 1. İkame / "yerine ne kullanabilirim" soruları
    if any(k in q_canon for k in ("yerine", "yoksa", "alternatif", "ikame", "kullanabilir")):
        for ing_key, options in SAFE_SUBSTITUTIONS.items():
            if ing_key in q_canon:
                for alt_text, alt_allergens in options:
                    if not alt_allergens.intersection(blocked_allergens):
                        return (
                            f"{recipe.title} tarifinin {step.step_no}. adımında bunun yerine güvenle "
                            f"{alt_text} kullanabilirsin; kıvam ve lezzeti koruyacaktır."
                        )
        return (
            f"Bu adımda eksik olan malzemeyi atlayabilir veya tarifteki mevcut yağ/su dengesini koruyarak "
            f"devam edebilirsin. Şu anki işlem: {step.instruction}"
        )

    # 2. Süre / dakika / ne kadar pişmeli soruları
    if any(k in q_canon for k in ("kac dk", "kac dakika", "ne kadar sure", "sure", "dakika", "zaman")):
        if step.timer_sec:
            mins = max(1, round(step.timer_sec / 60))
            return (
                f"Bu adım için önerilen süre yaklaşık {mins} dakika ({step.timer_sec} saniye). "
                f"Tarifin toplam hazırlık süresi ise {recipe.prep_min} dakikadır."
            )
        return (
            f"Bu adım bir ön hazırlık aşamasıdır, sabit bir pişirme sayacı gerekmez; malzemeler hazır olduğunda "
            f"bir sonraki adıma geçebilirsin (Toplam tarif süresi: {recipe.prep_min} dk)."
        )

    # 3. Ateş / sıcaklık / kısık-yüksek ateş soruları
    if any(k in q_canon for k in ("ates", "derece", "firin", "kisik", "yuksek", "yanma")):
        tip_part = f" İpucu: {step.tip}" if step.tip else ""
        return (
            f"{recipe.title} tarifinin bu aşamasında kontrollü orta-kısık ateş kullanmak malzemelerin yanmadan "
            f"dengeli pişmesini sağlar.{tip_part}"
        )

    # 4. Porsiyon / kaç kişilik / kalori soruları
    if any(k in q_canon for k in ("kisi", "porsiyon", "kalori", "besin")):
        return (
            f"{recipe.title} tarifi {recipe.servings} kişiliktir ve porsiyon başına yaklaşık "
            f"{recipe.calories} kcal enerji içerir. Malzeme ölçülerini kişi sayısına göre orantılı artırabilirsin."
        )

    # 5. Genel adım açıklaması
    tip_info = f" Ayrıca dikkat etmen gereken püf noktası: {step.tip}" if step.tip else ""
    return (
        f"Şu an {recipe.title} tarifinin {step.step_no}. adımındayız: {step.instruction}{tip_info}"
    )
