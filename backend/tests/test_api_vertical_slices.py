"""Tüm 4 Ekip Üyesinin Uçtan Uca FastAPI & Veri Hattı Bütünleşik Testleri"""
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_pipeline.run_pipeline import run_etl_pipeline


def _auth_headers(client, email="demo@tarifimcepte.com", password="Demo1234!"):
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_onur_register_login_profile_survey_and_blacklist_isolation(client):
    # 1. Yeni kullanıcı kaydı
    reg = client.post(
        "/auth/register",
        json={"email": "yeni@test.com", "password": "Password123!", "full_name": "Test Öğrenci"},
    )
    assert reg.status_code == 201
    token_a = reg.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Profil okuma
    me = client.get("/users/me", headers=headers_a)
    assert me.status_code == 200
    assert me.json()["email"] == "yeni@test.com"

    # 3. Anket soruları ve cevap kaydetme
    qs = client.get("/survey/questions").json()
    assert len(qs) >= 5
    save_s = client.post(
        "/survey",
        headers=headers_a,
        json={
            "answers": [
                {"question_id": qs[0]["id"], "mood": qs[0]["mood"], "preferred_categories": ["Tatlı"]}
            ]
        },
    )
    assert save_s.status_code == 200
    assert save_s.json()[0]["answer_json"]["preferred_categories"] == ["Tatlı"]

    # 4. Kara liste ekleme & başka kullanıcının silememesi (izolasyon)
    bl_add = client.post(
        "/blacklist",
        headers=headers_a,
        json={"allergen_tag": "gluten", "reason": "alerji"},
    )
    assert bl_add.status_code == 201
    bl_id = bl_add.json()["id"]

    headers_demo = _auth_headers(client)
    forbidden_del = client.delete(f"/blacklist/{bl_id}", headers=headers_demo)
    assert forbidden_del.status_code == 404  # Kullanıcı yalnızca kendi verisini silebilir!

    ok_del = client.delete(f"/blacklist/{bl_id}", headers=headers_a)
    assert ok_del.status_code == 204


def test_ahmet_market_search_price_detail_budget_and_etl(client):
    # 1. Market arama
    s = client.get("/market/search?q=süt")
    assert s.status_code == 200
    data = s.json()
    assert data["total_count"] >= 1
    milk = data["items"][0]
    assert milk["avg_unit_price"] > 0
    assert len(milk["offers"]) >= 3  # Migros, A101, CarrefourSA

    # 2. Tekil malzeme fiyat detayı
    det = client.get(f"/market/ingredients/{milk['ingredient_id']}/price")
    assert det.status_code == 200
    assert det.json()["ingredient_id"] == milk["ingredient_id"]

    # 3. Bütçe tahmini
    b_ok = client.post(
        "/budget/estimate",
        json={
            "items": [{"ingredient_name": "Süt", "quantity": 1, "unit": "l"}],
            "budget_tl": 100.0,
        },
    )
    assert b_ok.status_code == 200
    assert b_ok.json()["within_budget"] is True

    # 4. Canlı MarketFiyatı API ETL veri hattı (3 örnek malzeme ile hızlı canlı doğrulama)
    etl_res = run_etl_pipeline(
        save_to_db=False,
        ingredient_names=["Süt", "Makarna", "Domates Salçası"],
    )
    assert etl_res["scraped_count"] >= 3
    assert etl_res["matched_count"] >= 3


def test_aliefe_recommendations_mode1_mode2_and_feedback(client):
    headers = _auth_headers(client)

    # Mod 1 öneri
    rec1 = client.post(
        "/recommendations",
        headers=headers,
        json={
            "available_ingredients": ["Yumurta", "Domates", "Yeşil Biber", "Tereyağı"],
            "mode": 1,
            "mood": "yorgun",
            "top_k": 5,
        },
    )
    assert rec1.status_code == 200
    r1_data = rec1.json()
    assert len(r1_data["recommendations"]) >= 1
    assert r1_data["recommendations"][0]["estimated_missing_cost_tl"] == 0.0

    # Geri bildirim kaydı
    log_id = r1_data["log_id"]
    chosen_id = r1_data["recommendations"][0]["recipe_id"]
    fb = client.post(
        f"/recommendations/{log_id}/feedback",
        headers=headers,
        json={"chosen_recipe_id": chosen_id, "rating": 5, "note": "Çok pratikti"},
    )
    assert fb.status_code == 200
    assert fb.json()["feedback"] == 5

    # Mod 2 bütçeli öneri (Demo kullanıcısının yer fıstığı alerjisi sızmamalı!)
    rec2 = client.post(
        "/recommendations",
        headers=headers,
        json={
            "available_ingredients": ["Yumurta", "Toz Şeker", "Un", "Tereyağı", "Bitter Çikolata"],
            "mode": 2,
            "budget_tl": 90.0,
            "mood": "mutlu",
            "top_k": 5,
        },
    )
    assert rec2.status_code == 200
    titles2 = [c["title"] for c in rec2.json()["recommendations"]]
    assert "Fıstıklı Çikolatalı Kurabiye" not in titles2


def test_yunus_recipes_and_interactive_cooking_session_with_allergen_guard(client):
    headers = _auth_headers(client)

    recipes = client.get("/recipes").json()
    assert len(recipes) >= 20
    first_id = recipes[0]["id"]

    # Oturum başlat
    cs = client.post("/cooking-sessions", headers=headers, json={"recipe_id": first_id})
    assert cs.status_code == 201
    session_id = cs.json()["session_id"]
    assert cs.json()["current_step"] == 1

    # İleri adım
    nxt = client.post(f"/cooking-sessions/{session_id}/next", headers=headers)
    assert nxt.status_code == 200
    assert nxt.json()["current_step"] == 2

    # Geri adım
    prv = client.post(f"/cooking-sessions/{session_id}/prev", headers=headers)
    assert prv.status_code == 200
    assert prv.json()["current_step"] == 1

    # Bağlamsal soru sor (tereyağı ikamesi)
    ask_ok = client.post(
        f"/cooking-sessions/{session_id}/ask",
        headers=headers,
        json={"question": "Tereyağı yerine ne kullanabilirim?"},
    )
    assert ask_ok.status_code == 200
    assert "yağ" in ask_ok.json()["answer"].lower()

    # Kara listedeki alerjeni (fıstık) sormaya çalış -> güvenlik filtresi devreye girmeli!
    ask_allergen = client.post(
        f"/cooking-sessions/{session_id}/ask",
        headers=headers,
        json={"question": "Üzerine fıstık ekleyebilir miyim?"},
    )
    assert ask_allergen.status_code == 200
    assert ask_allergen.json()["safety_filtered"] is True
    assert len(ask_allergen.json()["qa_history"]) >= 2


def test_ai_latency_circuit_breaker_and_blacklist_deduplication(client):
    import time

    headers = _auth_headers(client)
    # 1. Kara liste yinelenme koruması
    r1 = client.post("/blacklist", headers=headers, json={"allergen_tag": "susam", "reason": "alerji"})
    r2 = client.post("/blacklist", headers=headers, json={"allergen_tag": "susam", "reason": "alerji"})
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]

    # 2. Pişirme rehberi 4 ardışık AI çağrısı 16s yerine < 2.0s içinde tamamlanmalı
    recipes = client.get("/recipes").json()
    t0 = time.perf_counter()
    cs = client.post("/cooking-sessions", headers=headers, json={"recipe_id": recipes[0]["id"]})
    sid = cs.json()["session_id"]
    client.post(f"/cooking-sessions/{sid}/next", headers=headers)
    ask = client.post(f"/cooking-sessions/{sid}/ask", headers=headers, json={"question": "Ateş nasıl olmalı?"})
    client.get(f"/cooking-sessions/{sid}", headers=headers)
    elapsed = time.perf_counter() - t0
    assert ask.status_code == 200
    assert elapsed < 2.0, f"AI pişirme oturumu akışı çok yavaş: {elapsed:.2f}s"
