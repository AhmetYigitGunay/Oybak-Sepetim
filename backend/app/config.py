"""TarifimCepte — Uygulama Yapılandırması (Ortak Katman)"""
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    app_name: str = "TarifimCepte API"
    app_version: str = "1.0.0"
    database_url: str = f"sqlite:///{(BASE_DIR / 'tarifimcepte.db').as_posix()}"
    jwt_secret_key: str = "tarifimcepte-dev-jwt-secret-key-2026-sube1-grup5"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    mood_model_path: str = str(REPO_ROOT / "ml" / "models" / "mood_clf.joblib")
    ranker_model_path: str = str(REPO_ROOT / "ml" / "models" / "ranker.joblib")

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "tarifimcepte-gemma"
    ollama_timeout_seconds: float = 2.5
    ollama_connect_timeout_seconds: float = 0.15
    ollama_circuit_breaker_cooldown_seconds: float = 60.0

    default_pantry_staples: str = (
        "su,tuz,sıvı yağ,karabiber,zeytinyağı,kuru soğan,sarımsak,patates,domates salçası,toz şeker"
    )

    model_config = SettingsConfigDict(
        env_file=[str(REPO_ROOT / ".env"), str(BASE_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_database_url(self) -> str:
        if self.database_url.startswith("sqlite:///./"):
            rel_name = self.database_url.removeprefix("sqlite:///./")
            return f"sqlite:///{(BASE_DIR / rel_name).as_posix()}"
        return self.database_url

    @property
    def pantry_staples_list(self) -> List[str]:
        return [item.strip().lower() for item in self.default_pantry_staples.split(",") if item.strip()]


settings = Settings()
