"""TarifimCepte — FastAPI Ana Uygulama Giriş Noktası (Backend + Swagger UI + Mobil Web Arayüzü)"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.ai.ranker import ranker_engine
from app.config import settings
from app.database import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.routers import auth, blacklist, market, recipes, recommendations, survey
from app.services.seed import seed_database_if_empty

WEB_DIR = Path(__file__).resolve().parent / "web"


def initialize_database_and_models() -> None:
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE VIEW IF NOT EXISTS vw_ingredient_price_summary AS
                SELECT
                    mp.ingredient_id AS ingredient_id,
                    i.name AS ingredient_name,
                    mp.normalized_unit AS unit,
                    ROUND(AVG(mp.normalized_unit_price), 2) AS avg_unit_price,
                    ROUND(MIN(mp.normalized_unit_price), 2) AS min_unit_price,
                    ROUND(MAX(mp.normalized_unit_price), 2) AS max_unit_price,
                    COUNT(mp.id) AS sample_count,
                    MAX(mp.scraped_at) AS latest_scraped_at
                FROM market_products mp
                INNER JOIN ingredients i ON i.id = mp.ingredient_id
                WHERE mp.ingredient_id IS NOT NULL
                GROUP BY mp.ingredient_id, i.name, mp.normalized_unit;
                """
            )
        )
    with SessionLocal() as db:
        seed_database_if_empty(db)
    ranker_engine.load_models()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database_and_models()
    yield


app = FastAPI(
    title="TarifimCepte API",
    description=(
        "İleri Programlama Ders Projesi (Şube 1 Grup 5) — "
        "Kural Tabanlı Alerjen Filtresi, Ruh Hali & Sıralama Yapay Zekası, "
        "Market Ortalama Fiyat/Bütçe Servisi ve Adım Adım Pişirme Rehberi REST API'si."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# PDF mimarisindeki kök REST yolları
for r in (
    auth.router,
    survey.router,
    blacklist.router,
    market.router,
    recommendations.router,
    recipes.router,
):
    app.include_router(r)
    app.include_router(r, prefix="/api/v1", include_in_schema=False)

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/health", tags=["Sistem"])
def health_check():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "models_loaded": ranker_engine.loaded,
        "mood_clf_ready": ranker_engine.mood_clf is not None,
        "ranker_ready": ranker_engine.ranker_model is not None,
    }


@app.get("/", include_in_schema=False)
def root_ui():
    index_file = WEB_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return RedirectResponse(url="/docs")


@app.get("/app", include_in_schema=False)
def mobile_web_ui():
    return FileResponse(str(WEB_DIR / "index.html"))
