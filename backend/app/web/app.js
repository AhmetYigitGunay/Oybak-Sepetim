// TarifimCepte — Etkileşimli Mobil Web İstemcisi (Tüm 4 Dikey Dilim Uçtan Uca)
const state = {
  token: localStorage.getItem("tc_jwt") || null,
  user: null,
  pantry: ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı", "Makarna"],
  mode: 1,
  mood: "mutlu",
  allIngredients: [],
  surveyQuestions: [],
  surveySelections: {},
  onboardingStep: 0,
  budgetCart: [],
  activeSession: null,
  timerRemaining: 0,
  timerInitial: 0,
  timerInterval: null,
  lastRecLogId: null,
};

const QUICK_ING_PICKS = [
  "Yumurta", "Domates", "Yeşil Biber", "Süt", "Toz Şeker", "Un", "Kakao", "Bitter Çikolata",
  "Makarna", "Pirinç", "Tavuk Göğsü", "Yoğurt", "Patates", "Kuru Soğan",
  "Tereyağı", "Domates Salçası", "Kaşar Peyniri", "Kırmızı Mercimek", "Muz", "Yulaf Ezmesi"
];

function showToast(msg) {
  const el = document.getElementById("toastBox");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 2800);
}

function logApiCall(method, path, status, ms) {
  const stream = document.getElementById("apiLogStream");
  if (!stream) return;
  const div = document.createElement("div");
  div.className = "log-entry";
  const color = status < 400 ? "var(--sage)" : "var(--danger)";
  div.innerHTML = `<span><strong style="color:${color}">${method}</strong> ${path}</span><strong>${status} (${ms} ms)</strong>`;
  stream.prepend(div);

  const badge = document.getElementById("avgLatencyBadge");
  if (badge) badge.textContent = `Son yanıt: ${ms} ms`;
}

async function apiFetch(path, options = {}) {
  const t0 = performance.now();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  const resp = await fetch(path, { ...options, headers });
  const ms = Math.round(performance.now() - t0);
  logApiCall(options.method || "GET", path, resp.status, ms);

  if (resp.status === 204) return null;
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `İstek hatası (${resp.status})`);
  }
  return data;
}

function scrollScreenToTop() {
  const appScreen = document.getElementById("appScreen");
  if (appScreen) appScreen.scrollTop = 0;
  document.querySelectorAll(".screen-view").forEach((s) => (s.scrollTop = 0));
  window.scrollTo({ top: 0, behavior: "instant" });
}

function switchScreen(screenId) {
  document.querySelectorAll(".screen-view").forEach((s) => s.classList.remove("active"));
  document.getElementById(screenId)?.classList.add("active");
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.target === screenId);
  });
  scrollScreenToTop();
  requestAnimationFrame(scrollScreenToTop);
}

function updateAuthUI() {
  const loggedIn = Boolean(state.token && state.user);
  document.getElementById("bottomNav").classList.toggle("hidden", !loggedIn);
  document.getElementById("logoutBtn").classList.toggle("hidden", !loggedIn);
  document.getElementById("headerUserSubtitle").textContent = loggedIn
    ? `${state.user.full_name} · Kara Liste: ${state.user.blacklist_count}`
    : "Akıllı Mutfak & Market Asistanı";

  if (loggedIn) {
    switchScreen("screen-recommend");
  } else {
    switchScreen("screen-auth");
  }
}

// --- 1. KİMLİK DOĞRULAMA ---
async function performLogin(email, password) {
  try {
    const res = await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    state.token = res.access_token;
    state.user = res.user;
    localStorage.setItem("tc_jwt", state.token);
    updateAuthUI();
    await loadPostAuthData();
    showToast(`Hoş geldin, ${res.user.full_name}!`);
  } catch (err) {
    showToast(err.message);
  }
}

async function loadPostAuthData() {
  await Promise.all([
    loadIngredientsCatalog(),
    loadBlacklist(),
    loadSurveyData(),
    loadAllRecipes(),
    searchMarket(""),
  ]);
}

// --- 2. EVDEKİ MALZEMELER & ÖNERİ MOTORU ---
function renderPantry() {
  const wrap = document.getElementById("selectedIngredients");
  wrap.innerHTML = "";
  state.pantry.forEach((name, idx) => {
    const span = document.createElement("span");
    span.className = "ing-chip";
    span.innerHTML = `${name} <button type="button" data-rm="${idx}">×</button>`;
    wrap.appendChild(span);
  });
  wrap.querySelectorAll("button[data-rm]").forEach((btn) => {
    btn.onclick = () => {
      state.pantry.splice(Number(btn.dataset.rm), 1);
      renderPantry();
    };
  });

  const qWrap = document.getElementById("quickIngredientButtons");
  qWrap.innerHTML = "";
  QUICK_ING_PICKS.forEach((item) => {
    if (state.pantry.includes(item)) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "quick-chip";
    b.textContent = `+ ${item}`;
    b.onclick = () => {
      state.pantry.push(item);
      renderPantry();
    };
    qWrap.appendChild(b);
  });
}

async function runRecommendations() {
  const budgetVal = state.mode === 2 ? Number(document.getElementById("budgetInput").value || 0) : null;
  try {
    const res = await apiFetch("/recommendations", {
      method: "POST",
      body: JSON.stringify({
        available_ingredients: state.pantry,
        mode: state.mode,
        budget_tl: budgetVal > 0 ? budgetVal : null,
        mood: state.mood,
        top_k: 5,
      }),
    });
    state.lastRecLogId = res.log_id;
    const banner = document.getElementById("recommendationSummary");
    banner.classList.remove("hidden");
    banner.textContent = `A) Kural Filtresi: ${res.total_candidates_evaluated} tarif tarandı, alerjen/kara liste ve Mod ${res.mode} kurallarından ${res.passed_rule_filter_count} aday geçti → B) AI Sıralama ile en iyi ${res.recommendations.length} tarif listelendi.`;

    const container = document.getElementById("recommendationResults");
    container.innerHTML = "";
    if (res.recommendations.length === 0) {
      container.innerHTML = `<div class="section-card"><p class="muted-text">Bu malzeme/bütçe kısıtıyla eşleşen tarif bulunamadı. Mod 2'ye geçmeyi veya birkaç malzeme daha eklemeyi deneyin!</p></div>`;
      return;
    }

    res.recommendations.forEach((r) => {
      const missingHtml = r.missing_ingredients.length
        ? `<div class="missing-alert">🛒 <strong>Eksik Market Paketi (${r.missing_ingredients.length}):</strong> ${r.missing_ingredients
            .map((m) => `${m.cheapest_product || m.name} (${m.estimated_cost_tl.toFixed(2)} ₺${m.cheapest_market ? " · " + m.cheapest_market : ""})`)
            .join(", ")} — <strong>Market Toplamı: ${r.estimated_missing_cost_tl.toFixed(2)} ₺</strong></div>`
        : `<div class="missing-alert" style="background:#f0fdf4;border-color:#bbf7d0;color:#166534">✅ Evdeki malzemelerinizle ek masrafsız (0 ₺) hemen pişirebilirsiniz!</div>`;

      const card = document.createElement("div");
      card.className = "recipe-card";
      card.innerHTML = `
        <div class="rc-top">
          <div class="rc-title-wrap">
            <span class="rc-emoji">${r.image_emoji}</span>
            <div>
              <div class="rc-title">${r.title}</div>
              <div class="rc-meta">${r.category} · ⏱ ${r.prep_min} dk · 🔥 ${r.calories} kcal · ${r.difficulty}</div>
            </div>
          </div>
          <span class="score-pill">${r.rank_score} Puan</span>
        </div>
        <div class="rc-why">💡 ${r.explanation}</div>
        ${missingHtml}
        <div class="rc-actions">
          <button class="primary-btn tactile-btn" data-cook="${r.recipe_id}">👨‍🍳 Adım Adım Pişir</button>
          <div class="star-bar" data-rec="${r.recipe_id}" title="Öneriyi Puanla">
            ${[1, 2, 3, 4, 5].map((s) => `<button class="star-btn" data-star="${s}">⭐</button>`).join("")}
          </div>
        </div>
      `;
      container.appendChild(card);
    });

    container.querySelectorAll("button[data-cook]").forEach((b) => {
      b.onclick = () => startCookingSession(Number(b.dataset.cook));
    });
    container.querySelectorAll(".star-bar").forEach((bar) => {
      const recipeId = Number(bar.dataset.rec);
      bar.querySelectorAll(".star-btn").forEach((sb) => {
        sb.onclick = async () => {
          const rating = Number(sb.dataset.star);
          await apiFetch(`/recommendations/${state.lastRecLogId}/feedback`, {
            method: "POST",
            body: JSON.stringify({ chosen_recipe_id: recipeId, rating }),
          });
          bar.querySelectorAll(".star-btn").forEach((x) => x.classList.toggle("rated", Number(x.dataset.star) <= rating));
          showToast(`${rating}/5 yıldız geri bildiriminiz kaydedildi!`);
        };
      });
    });
  } catch (err) {
    showToast(err.message);
  }
}

// --- 3. TARİFLER & ADIM ADIM PİŞİRME REHBERİ ---
async function loadAllRecipes(q = "") {
  const list = await apiFetch(`/recipes?q=${encodeURIComponent(q)}`);
  const wrap = document.getElementById("allRecipesList");
  wrap.innerHTML = "";
  list.forEach((r) => {
    const div = document.createElement("div");
    div.className = "recipe-card";
    div.innerHTML = `
      <div class="rc-top">
        <div class="rc-title-wrap">
          <span class="rc-emoji">${r.image_emoji}</span>
          <div>
            <div class="rc-title">${r.title}</div>
            <div class="rc-meta">${r.category} · ${r.servings} Kişilik · ⏱ ${r.prep_min} dk · Tahmini Porsiyon Maliyeti: ~${r.total_estimated_cost_tl.toFixed(2)} ₺</div>
          </div>
        </div>
      </div>
      <p class="muted-text">${r.description}</p>
      <div class="rc-actions">
        <button class="primary-btn tactile-btn" data-start-cook="${r.id}">👨‍🍳 Adım Adım Başla</button>
      </div>
    `;
    wrap.appendChild(div);
  });
  wrap.querySelectorAll("[data-start-cook]").forEach((b) => {
    b.onclick = () => startCookingSession(Number(b.dataset.startCook));
  });
}

async function openRecipeDetail(recipeId) {
  switchScreen("screen-cooking");
  const r = await apiFetch(`/recipes/${recipeId}`);
  const panel = document.getElementById("recipeDetailPanel");
  panel.classList.remove("hidden");
  panel.innerHTML = `
    <div class="card-head">
      <h3>${r.image_emoji} ${r.title}</h3>
      <button class="text-btn" id="closeDetailBtn">Kapat</button>
    </div>
    <p class="muted-text">${r.description}</p>
    <p class="mt-6" style="font-size:0.76rem;font-weight:700">Malzemeler (${r.servings} kişilik · ~${r.total_estimated_cost_tl.toFixed(2)} ₺):</p>
    <ul style="padding-left:18px;font-size:0.78rem;margin:6px 0">
      ${r.ingredients
        .map(
          (i) =>
            `<li>${i.name}: ${i.quantity} ${i.unit} ${i.is_optional ? "(isteğe bağlı)" : ""} ${
              i.allergen_tags.length ? `<span style="color:#dc2626">[Alerjen: ${i.allergen_tags.join(", ")}]</span>` : ""
            }</li>`
        )
        .join("")}
    </ul>
    <button class="primary-btn full-btn mt-6" id="detailStartCookBtn">👨‍🍳 İnteraktif Adım Adım Rehberi Başlat</button>
  `;
  document.getElementById("closeDetailBtn").onclick = () => panel.classList.add("hidden");
  document.getElementById("detailStartCookBtn").onclick = () => {
    panel.classList.add("hidden");
    startCookingSession(r.id);
  };
}

function stopTimer() {
  if (state.timerInterval) {
    clearInterval(state.timerInterval);
    state.timerInterval = null;
  }
  document.getElementById("timerToggleBtn").textContent = "▶ Başlat";
}

function formatSec(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

function renderCookingSession(cs) {
  state.activeSession = cs;
  stopTimer();
  document.getElementById("activeSessionPanel").classList.remove("hidden");
  scrollScreenToTop();
  requestAnimationFrame(scrollScreenToTop);
  document.getElementById("sessionRecipeTitle").textContent = cs.recipe_title;
  document.getElementById("stepCounterText").textContent =
    cs.status === "completed" ? `🎉 Tamamlandı (${cs.total_steps}/${cs.total_steps})` : `Adım ${cs.current_step} / ${cs.total_steps}`;
  document.getElementById("llmSourceBadge").textContent =
    cs.llm_source === "ollama" ? "Gemma QLoRA (Ollama)" : "Onaylı Akıllı Rehber";
  document.getElementById("stepProgressFill").style.width = `${Math.round((cs.current_step / cs.total_steps) * 100)}%`;
  document.getElementById("stepFriendlyText").textContent = cs.friendly_narration;

  const tipBox = document.getElementById("stepTipBox");
  if (cs.chef_tip) {
    tipBox.classList.remove("hidden");
    tipBox.textContent = `💡 Püf Noktası: ${cs.chef_tip}`;
  } else {
    tipBox.classList.add("hidden");
  }

  const timerWidget = document.getElementById("timerWidget");
  if (cs.timer_sec) {
    timerWidget.classList.remove("hidden");
    state.timerInitial = cs.timer_sec;
    state.timerRemaining = cs.timer_sec;
    document.getElementById("timerDisplay").textContent = formatSec(cs.timer_sec);
  } else {
    timerWidget.classList.add("hidden");
  }

  const ingListEl = document.getElementById("sessionIngredientsList");
  if (ingListEl) {
    ingListEl.innerHTML = (cs.ingredients || [])
      .map(
        (i) => `
        <li class="session-ing-item" onclick="this.classList.toggle('checked')">
          <span>${i.name}${i.is_optional ? " <em style='color:var(--muted)'>(isteğe bağlı)</em>" : ""}</span>
          <span class="session-ing-qty">${i.quantity} ${i.unit}</span>
        </li>`
      )
      .join("");
  }

  const prevBtn = document.getElementById("prevStepBtn");
  const nextBtn = document.getElementById("nextStepBtn");
  if (prevBtn) {
    prevBtn.disabled = cs.current_step <= 1;
    prevBtn.style.opacity = cs.current_step <= 1 ? "0.45" : "1";
  }
  if (nextBtn) {
    nextBtn.textContent = cs.current_step >= cs.total_steps ? "Bitir ✓" : "Sonraki adım";
  }

  const qaList = document.getElementById("qaHistoryList");
  qaList.innerHTML = (cs.qa_history || [])
    .slice()
    .reverse()
    .map(
      (item) => `
      <div class="qa-item">
        <strong>Soru (Adım ${item.step_no}): ${item.question}</strong>
        <span>${item.answer}</span>
      </div>`
    )
    .join("");
}

async function startCookingSession(recipeId) {
  switchScreen("screen-cooking");
  const cs = await apiFetch("/cooking-sessions", {
    method: "POST",
    body: JSON.stringify({ recipe_id: recipeId }),
  });
  renderCookingSession(cs);
  showToast("Adım adım pişirme rehberi başlatıldı!");
}

const EXTRA_BLACKLIST_INGREDIENTS = [
  "Acı Biber", "Antep Fıstığı", "Avokado", "Badem", "Barbunya", "Bezelye", "Biber Salçası",
  "Brokoli", "Cheddar Peyniri", "Çilek", "Dana Eti", "Dereotu", "Dolmalık Fıstık", "Elma",
  "Fındık", "Galeta Unu", "Hamsi", "Hardal", "Haşhaş", "Hindi", "Hurma", "İncir", "Kabak",
  "Kabartma Tozu", "Kaju", "Kapya Biber", "Karides", "Karnabahar", "Kefir", "Kekik", "Kereviz",
  "Ketçap", "Kırmızı Biber", "Kimyon", "Kinoa", "Kivi", "Köri", "Kuru Fasulye", "Kuru Nane",
  "Kuş Üzümü", "Kuzu Eti", "Labne", "Lahana", "Lavaş", "Lor Peyniri", "Marul", "Maya",
  "Mayonez", "Mısır Nişastası", "Midye", "Mozzarella", "Nar Ekşisi", "Pastırma", "Pekmez",
  "Pırasa", "Portakal", "Pul Biber", "Roka", "Salam", "Semizotu", "Sirke", "Soğan", "Somon",
  "Sosis", "Soya Sosu", "Sumak", "Susam", "Tarçın", "Taze Fasulye", "Taze Nane", "Taze Soğan",
  "Turşu", "Üzüm", "Vanilya", "Yeşil Mercimek", "Yufka", "Zencefil", "Zerdeçal", "Zeytin",
];

// --- 4. MARKET & BÜTÇE ---
async function loadIngredientsCatalog() {
  const items = await apiFetch("/market/ingredients");
  state.allIngredients = items;

  const dl = document.getElementById("ingAutocomplete");
  dl.innerHTML = items.map((i) => `<option value="${i.ingredient_name}"></option>`).join("");

  const targetSel = document.getElementById("blTargetSelect");
  if (targetSel) {
    const oldGroup = targetSel.querySelector('optgroup[data-all-ings="1"]');
    if (oldGroup) oldGroup.remove();

    const merged = [];
    const seenLower = new Set();

    items.forEach((i) => {
      const low = i.ingredient_name.toLowerCase();
      seenLower.add(low);
      merged.push({
        value: `ing:${i.ingredient_id}`,
        label: i.ingredient_name,
        sortKey: i.ingredient_name,
      });
    });

    EXTRA_BLACKLIST_INGREDIENTS.forEach((name) => {
      const low = name.toLowerCase();
      if (!seenLower.has(low)) {
        seenLower.add(low);
        merged.push({
          value: `tag:${low}`,
          label: name,
          sortKey: name,
        });
      }
    });

    merged.sort((a, b) => a.sortKey.localeCompare(b.sortKey, "tr"));

    const grp = document.createElement("optgroup");
    grp.label = `Tüm Malzemeler (${merged.length} adet · Temel Kiler Dahil)`;
    grp.setAttribute("data-all-ings", "1");
    merged.forEach((entry) => {
      const opt = document.createElement("option");
      opt.value = entry.value;
      opt.textContent = entry.label;
      grp.appendChild(opt);
    });
    targetSel.appendChild(grp);
  }
}

function renderBudgetCart() {
  const wrap = document.getElementById("budgetCartItems");
  if (!state.budgetCart.length) {
    wrap.innerHTML = `<span class="muted-text">Aşağıdaki market listesinden "+ Sepete Ekle" ile maliyet testi yapabilirsiniz.</span>`;
    return;
  }
  wrap.innerHTML = state.budgetCart
    .map(
      (c, idx) =>
        `<span class="ing-chip">${c.name} (1 ${c.unit}) <button type="button" data-rmcart="${idx}">×</button></span>`
    )
    .join("");
  wrap.querySelectorAll("[data-rmcart]").forEach((b) => {
    b.onclick = () => {
      state.budgetCart.splice(Number(b.dataset.rmcart), 1);
      renderBudgetCart();
    };
  });
}

async function searchMarket(query) {
  const res = await apiFetch(`/market/search?q=${encodeURIComponent((query || "").trim())}`);
  const wrap = document.getElementById("marketResultsList");
  wrap.innerHTML = "";
  if (!res.items.length) {
    wrap.innerHTML = `<div class="surface-card"><p class="muted-text">Aramanızla eşleşen ürün bulunamadı.</p></div>`;
    return;
  }
  res.items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "recipe-card";
    div.innerHTML = `
      <div class="rc-top">
        <div>
          <div class="rc-title">${item.ingredient_name}</div>
          <div class="rc-meta">${item.category} · ${item.sample_count} market ortalaması · Min ${item.min_unit_price} ₺ – Maks ${item.max_unit_price} ₺</div>
        </div>
        <span class="score-pill">${item.avg_unit_price.toFixed(2)} ₺ / ${item.unit}</span>
      </div>
      <div class="offers-list">
        ${item.offers
          .map(
            (o) =>
              `<div class="offer-row"><span>${o.market_badge} ${o.market_name}: ${o.raw_name}</span><strong>${o.package_price.toFixed(2)} ₺</strong></div>`
          )
          .join("")}
      </div>
      <div class="rc-actions">
        <button class="secondary-btn" data-add-budget="${item.ingredient_id}" data-ingname="${item.ingredient_name}" data-unit="${item.unit}">+ Bütçe Sepetine Ekle</button>
      </div>
    `;
    wrap.appendChild(div);
  });

  wrap.querySelectorAll("[data-add-budget]").forEach((b) => {
    b.onclick = () => {
      state.budgetCart.push({
        ingredient_id: Number(b.dataset.addBudget),
        name: b.dataset.ingname,
        quantity: 1,
        unit: b.dataset.unit,
      });
      renderBudgetCart();
      showToast(`${b.dataset.ingname} bütçe sepetine eklendi.`);
    };
  });
}

// --- 5. KARA LİSTE & ANKET ---
async function loadBlacklist() {
  const list = await apiFetch("/blacklist");
  const me = await apiFetch("/users/me");
  state.user = me;
  document.getElementById("headerUserSubtitle").textContent = `${me.full_name} · Kara Liste: ${me.blacklist_count}`;

  const wrap = document.getElementById("blacklistItemsContainer");
  if (!list.length) {
    wrap.innerHTML = `<span class="muted-text">Henüz kara listede malzeme veya alerjen yok.</span>`;
    return;
  }
  wrap.innerHTML = list
    .map((b) => {
      const label = [b.ingredient_name, b.recipe_title, b.allergen_tag ? `Etiket: ${b.allergen_tag}` : null]
        .filter(Boolean)
        .join(" · ");
      return `<div class="bl-row">
        <span>${b.reason === "alerji" ? "🚨 Alerji" : "🙅 Sevmeme"}: ${label}</span>
        <button class="text-btn" data-del-bl="${b.id}">Sil</button>
      </div>`;
    })
    .join("");

  wrap.querySelectorAll("[data-del-bl]").forEach((btn) => {
    btn.onclick = async () => {
      await apiFetch(`/blacklist/${btn.dataset.delBl}`, { method: "DELETE" });
      await loadBlacklist();
      showToast("Kara liste kaydı silindi.");
    };
  });
}

async function loadSurveyData() {
  const [questions, answers] = await Promise.all([apiFetch("/survey/questions"), apiFetch("/survey")]);
  state.surveyQuestions = questions;
  state.surveySelections = {};
  answers.forEach((a) => {
    state.surveySelections[a.question_id] = a.answer_json?.preferred_categories || [];
  });

  const wrap = document.getElementById("surveyQuestionsContainer");
  wrap.innerHTML = "";
  questions.forEach((q) => {
    const selected = state.surveySelections[q.id] || [];
    const box = document.createElement("div");
    box.className = "survey-q-box";
    box.innerHTML = `
      <p>${q.question_text}</p>
      <div class="survey-opt-wrap" data-qid="${q.id}">
        ${q.options_json
          .map(
            (opt) =>
              `<button type="button" class="survey-opt ${selected.includes(opt) ? "selected" : ""}" data-opt="${opt}">${opt}</button>`
          )
          .join("")}
      </div>
    `;
    wrap.appendChild(box);
  });

  wrap.querySelectorAll(".survey-opt").forEach((btn) => {
    btn.onclick = () => {
      btn.classList.toggle("selected");
      const qid = Number(btn.parentElement.dataset.qid);
      const chosen = Array.from(btn.parentElement.querySelectorAll(".survey-opt.selected")).map((x) => x.dataset.opt);
      state.surveySelections[qid] = chosen;
    };
  });
}

// --- İLK KAYIT ADIM ADIM ANKET SİHİRBAZI (HER SORU TEK EKRAN) ---
function renderOnboardingStep() {
  const qs = state.surveyQuestions || [];
  if (!qs.length) {
    document.getElementById("bottomNav").classList.remove("hidden");
    switchScreen("screen-recommend");
    return;
  }
  const idx = Math.max(0, Math.min(state.onboardingStep, qs.length - 1));
  state.onboardingStep = idx;
  const q = qs[idx];
  const selected = state.surveySelections[q.id] || [];

  document.getElementById("onboardingStepCounter").textContent = `Soru ${idx + 1} / ${qs.length}`;
  document.getElementById("onboardingProgressFill").style.width = `${Math.round(((idx + 1) / qs.length) * 100)}%`;
  document.getElementById("onboardingQuestionText").textContent = q.question_text;

  const optsWrap = document.getElementById("onboardingOptionsWrap");
  optsWrap.innerHTML = q.options_json
    .map(
      (opt) =>
        `<button type="button" class="survey-opt ${selected.includes(opt) ? "selected" : ""}" data-opt="${opt}">${opt}</button>`
    )
    .join("");

  optsWrap.querySelectorAll(".survey-opt").forEach((btn) => {
    btn.onclick = () => {
      btn.classList.toggle("selected");
      const chosen = Array.from(optsWrap.querySelectorAll(".survey-opt.selected")).map((x) => x.dataset.opt);
      state.surveySelections[q.id] = chosen;
    };
  });

  const prevBtn = document.getElementById("onboardingPrevBtn");
  const nextBtn = document.getElementById("onboardingNextBtn");
  prevBtn.disabled = idx === 0;
  prevBtn.style.opacity = idx === 0 ? "0.45" : "1";
  nextBtn.textContent = idx === qs.length - 1 ? "Tamamla ve Başla ✓" : "İleri →";
}

function openOnboardingSurvey() {
  state.onboardingStep = 0;
  document.getElementById("bottomNav").classList.add("hidden");
  renderOnboardingStep();
  switchScreen("screen-onboarding-survey");
}

// --- ML METRİKLERİ PANELİ ---
async function loadMlMetrics() {
  try {
    const m = await apiFetch("/recommendations/metrics");
    const box = document.getElementById("mlMetricsBox");
    const f1 = m.mood_classifier?.macro_f1 ?? "-";
    const datasetSize = m.mood_classifier?.dataset_size ?? "-";
    const ndcg = m.ranker?.ndcg_at_5 ?? "-";
    const rankerPairs = m.ranker?.total_pairs ?? "-";
    const rubric = m.llm_guide?.finetuned_scores_1_to_5?.adimla_tutarlilik ?? "-";
    const llmTrain = m.llm_guide?.train_examples ?? "-";
    box.innerHTML = `
      <div class="metric-tile">
        <span class="metric-val">${f1}</span>
        <span class="metric-lbl">B1 Duygu Macro F1 (${datasetSize} tarif)</span>
      </div>
      <div class="metric-tile">
        <span class="metric-val">${ndcg}</span>
        <span class="metric-lbl">B2 Sıralama NDCG@5 (${rankerPairs} örnek)</span>
      </div>
      <div class="metric-tile">
        <span class="metric-val">${rubric}/5</span>
        <span class="metric-lbl">C LLM Tutarlılık (${llmTrain} örnek · 0 Sızıntı)</span>
      </div>
    `;
  } catch (_) {}
}

// --- OLAY DİNLEYİCİLERİ ---
document.addEventListener("DOMContentLoaded", async () => {
  setInterval(() => {
    const d = new Date();
    document.getElementById("clockText").textContent = d.toTimeString().slice(0, 5);
  }, 15000);

  document.getElementById("themeToggleBtn").onclick = () => {
    const html = document.documentElement;
    const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
    html.setAttribute("data-theme", next);
    localStorage.setItem("tc_theme", next);
    document.getElementById("themeToggleBtn").textContent = next === "dark" ? "☀️ Tema" : "🌙 Tema";
  };
  const savedTheme = localStorage.getItem("tc_theme");
  if (savedTheme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("themeToggleBtn").textContent = "☀️ Tema";
  }

  document.getElementById("toggleFrameBtn").onclick = () => {
    document.getElementById("workspaceShell").classList.toggle("fullscreen-mode");
  };
  document.getElementById("clearLogsBtn").onclick = () => {
    document.getElementById("apiLogStream").innerHTML = "";
  };

  // Auth sekmeleri
  document.querySelectorAll(".seg-tab").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll(".seg-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const isLogin = tab.dataset.authTab === "login";
      document.getElementById("loginForm").classList.toggle("hidden", !isLogin);
      document.getElementById("registerForm").classList.toggle("hidden", isLogin);
    };
  });

  document.getElementById("quickDemoLoginBtn").onclick = () => performLogin("demo@tarifimcepte.com", "Demo1234!");

  document.getElementById("loginForm").onsubmit = (e) => {
    e.preventDefault();
    performLogin(
      document.getElementById("loginEmail").value.trim(),
      document.getElementById("loginPassword").value
    );
  };

  document.getElementById("registerForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: document.getElementById("regName").value.trim(),
          email: document.getElementById("regEmail").value.trim(),
          password: document.getElementById("regPassword").value,
        }),
      });
      state.token = res.access_token;
      state.user = res.user;
      localStorage.setItem("tc_jwt", state.token);
      updateAuthUI();
      await loadPostAuthData();
      openOnboardingSurvey();
      showToast("Kayıt başarılı! 5 kısa soruyla damak zevkini tanıyalım.");
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("onboardingPrevBtn").onclick = () => {
    if (state.onboardingStep > 0) {
      state.onboardingStep -= 1;
      renderOnboardingStep();
    }
  };

  document.getElementById("onboardingNextBtn").onclick = async () => {
    const qs = state.surveyQuestions || [];
    if (state.onboardingStep < qs.length - 1) {
      state.onboardingStep += 1;
      renderOnboardingStep();
      return;
    }
    try {
      const answers = qs.map((q) => ({
        question_id: q.id,
        mood: q.mood,
        preferred_categories: state.surveySelections[q.id] || [],
        avoid_categories: [],
      }));
      await apiFetch("/survey", { method: "POST", body: JSON.stringify({ answers }) });
      await loadSurveyData();
      document.getElementById("bottomNav").classList.remove("hidden");
      switchScreen("screen-recommend");
      showToast("Tercihlerin kaydedildi! Sana özel önerilere hazırsın.");
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("onboardingSkipBtn").onclick = () => {
    document.getElementById("bottomNav").classList.remove("hidden");
    switchScreen("screen-recommend");
    showToast("Anketi dilediğin zaman Profil sekmesinden tamamlayabilirsin.");
  };

  document.getElementById("logoutBtn").onclick = () => {
    state.token = null;
    state.user = null;
    localStorage.removeItem("tc_jwt");
    updateAuthUI();
  };

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.onclick = () => switchScreen(btn.dataset.target);
  });

  // Malzeme ve Mod Kontrolleri
  renderPantry();
  document.getElementById("addIngBtn").onclick = () => {
    const inp = document.getElementById("ingInput");
    const val = inp.value.trim();
    if (val && !state.pantry.includes(val)) {
      state.pantry.push(val);
      inp.value = "";
      renderPantry();
    }
  };
  document.getElementById("clearPantryBtn").onclick = () => {
    state.pantry = [];
    renderPantry();
  };

  document.querySelectorAll(".mode-card").forEach((card) => {
    card.onclick = () => {
      document.querySelectorAll(".mode-card").forEach((c) => c.classList.remove("active"));
      card.classList.add("active");
      state.mode = Number(card.dataset.mode);
      document.getElementById("budgetInputBox").classList.toggle("hidden", state.mode !== 2);
    };
  });

  document.querySelectorAll(".mood-btn").forEach((mb) => {
    mb.onclick = () => {
      document.querySelectorAll(".mood-btn").forEach((b) => b.classList.remove("active"));
      mb.classList.add("active");
      state.mood = mb.dataset.mood;
    };
  });

  document.getElementById("runRecommendBtn").onclick = runRecommendations;

  // Adım Adım Pişirme Kontrolleri
  document.getElementById("closeSessionBtn").onclick = () => {
    stopTimer();
    document.getElementById("activeSessionPanel").classList.add("hidden");
  };
  document.getElementById("nextStepBtn").onclick = async () => {
    if (!state.activeSession) return;
    const isFinishing = state.activeSession.current_step >= state.activeSession.total_steps;
    const cs = await apiFetch(`/cooking-sessions/${state.activeSession.session_id}/next`, { method: "POST" });
    if (isFinishing || cs.status === "completed") {
      stopTimer();
      state.activeSession = null;
      document.getElementById("activeSessionPanel").classList.add("hidden");
      scrollScreenToTop();
      showToast(`🎉 Afiyet olsun! ${cs.recipe_title} tamamlandı.`);
      return;
    }
    renderCookingSession(cs);
  };
  document.getElementById("prevStepBtn").onclick = async () => {
    if (!state.activeSession) return;
    const cs = await apiFetch(`/cooking-sessions/${state.activeSession.session_id}/prev`, { method: "POST" });
    renderCookingSession(cs);
  };

  document.getElementById("timerToggleBtn").onclick = () => {
    if (state.timerInterval) {
      stopTimer();
      return;
    }
    document.getElementById("timerToggleBtn").textContent = "⏸ Duraklat";
    state.timerInterval = setInterval(() => {
      if (state.timerRemaining > 0) {
        state.timerRemaining -= 1;
        document.getElementById("timerDisplay").textContent = formatSec(state.timerRemaining);
      } else {
        stopTimer();
        showToast("⏰ Bu adımın süresi tamamlandı!");
      }
    }, 1000);
  };
  document.getElementById("timerResetBtn").onclick = () => {
    stopTimer();
    state.timerRemaining = state.timerInitial;
    document.getElementById("timerDisplay").textContent = formatSec(state.timerRemaining);
  };

  async function submitChefQuestion(qText) {
    if (!state.activeSession || !qText.trim()) return;
    const chips = document.querySelectorAll(".q-chip");
    chips.forEach((c) => (c.disabled = true));
    try {
      const res = await apiFetch(`/cooking-sessions/${state.activeSession.session_id}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: qText.trim() }),
      });
      state.activeSession.qa_history = res.qa_history || [
        ...(state.activeSession.qa_history || []),
        {
          step_no: res.step_no,
          question: res.question,
          answer: res.answer,
          safety_filtered: res.safety_filtered,
          llm_source: res.llm_source,
        },
      ];
      const prevBtn = document.getElementById("prevStepBtn");
  const nextBtn = document.getElementById("nextStepBtn");
  if (prevBtn) {
    prevBtn.disabled = cs.current_step <= 1;
    prevBtn.style.opacity = cs.current_step <= 1 ? "0.45" : "1";
  }
  if (nextBtn) {
    nextBtn.textContent = cs.current_step >= cs.total_steps ? "Bitir ✓" : "Sonraki adım";
  }

  const qaList = document.getElementById("qaHistoryList");
      qaList.innerHTML = state.activeSession.qa_history
        .slice()
        .reverse()
        .map(
          (item) => `
          <div class="qa-item">
            <strong>Soru (Adım ${item.step_no}): ${item.question}</strong>
            <span>${item.answer}</span>
          </div>`
        )
        .join("");
    } catch (err) {
      showToast(err.message);
    } finally {
      chips.forEach((c) => (c.disabled = false));
    }
  }

  document.querySelectorAll(".q-chip").forEach((qc) => {
    qc.onclick = () => submitChefQuestion(qc.dataset.q);
  });

  document.getElementById("recipeSearchInput").oninput = (e) => loadAllRecipes(e.target.value);

  // Market & Bütçe Kontrolleri
  let marketSearchTimer = null;
  const marketInput = document.getElementById("marketSearchInput");
  document.getElementById("marketSearchBtn").onclick = () => searchMarket(marketInput.value);
  marketInput.onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      searchMarket(marketInput.value);
    }
  };
  marketInput.oninput = () => {
    clearTimeout(marketSearchTimer);
    marketSearchTimer = setTimeout(() => searchMarket(marketInput.value), 180);
  };
  document.getElementById("clearBudgetCartBtn").onclick = () => {
    state.budgetCart = [];
    renderBudgetCart();
    document.getElementById("budgetEstimateOutput").classList.add("hidden");
  };
  document.getElementById("calcBudgetBtn").onclick = async () => {
    if (!state.budgetCart.length) {
      showToast("Önce listeden bütçe sepetine en az 1 ürün ekleyin.");
      return;
    }
    const lim = Number(document.getElementById("marketBudgetLimit").value || 0);
    const res = await apiFetch("/budget/estimate", {
      method: "POST",
      body: JSON.stringify({ items: state.budgetCart, budget_tl: lim }),
    });
    const out = document.getElementById("budgetEstimateOutput");
    out.classList.remove("hidden");
    out.classList.toggle("over", !res.within_budget);
    out.innerHTML = `
      <strong>Toplam Market Paket Maliyeti: ${res.total_estimated_cost_tl.toFixed(2)} ₺</strong><br/>
      Durum: ${res.within_budget ? `✅ Bütçe dahilinde! Kalan: ${res.remaining_budget_tl.toFixed(2)} ₺` : `⚠️ Bütçeyi ${Math.abs(res.remaining_budget_tl).toFixed(2)} ₺ aşıyor!`}
    `;
  };

  // Kara Liste & Anket Kayıt
  document.getElementById("addBlacklistBtn").onclick = async () => {
    const targetVal = document.getElementById("blTargetSelect").value;
    const reason = document.getElementById("blReasonSelect").value;

    let finalIngId = null;
    let tagVal = null;

    if (targetVal.startsWith("ing:")) {
      finalIngId = Number(targetVal.slice(4));
    } else if (targetVal.startsWith("tag:")) {
      tagVal = targetVal.slice(4);
    }

    if (!finalIngId && !tagVal) {
      showToast("Lütfen listeden bir malzeme veya alerjen seçin.");
      return;
    }

    try {
      await apiFetch("/blacklist", {
        method: "POST",
        body: JSON.stringify({
          ingredient_id: finalIngId,
          allergen_tag: tagVal || null,
          reason,
        }),
      });
      document.getElementById("blTargetSelect").value = "";
      await loadBlacklist();
      showToast("Kara listeye eklendi; öneri filtresi güncellendi.");
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("saveSurveyBtn").onclick = async () => {
    const answers = state.surveyQuestions.map((q) => ({
      question_id: q.id,
      mood: q.mood,
      preferred_categories: state.surveySelections[q.id] || [],
      avoid_categories: [],
    }));
    await apiFetch("/survey", { method: "POST", body: JSON.stringify({ answers }) });
    showToast("Anket tercihleriniz kaydedildi! Ana sayfaya yönlendiriliyorsunuz...");
    switchScreen("screen-recommend");
    const appScreen = document.getElementById("appScreen");
    if (appScreen) appScreen.scrollTop = 0;
  };

  await loadMlMetrics();
  loadIngredientsCatalog().catch(() => {});

  // Varsa mevcut oturumu doğrula
  if (state.token) {
    try {
      state.user = await apiFetch("/users/me");
      updateAuthUI();
      await loadPostAuthData();
    } catch (_) {
      state.token = null;
      localStorage.removeItem("tc_jwt");
      updateAuthUI();
    }
  }
});
