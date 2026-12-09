from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "Smart Urban Bus – Mysuru Pilot API"
    API_BASE_URL: str = "http://localhost:8000"

    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'data' / 'smart_urban_bus.db').as_posix()}"
    TEST_DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'data' / 'test_smart_urban_bus.db').as_posix()}"
    REDIS_URL: str = ""

    JWT_SECRET: str = "dev-secret-change-in-production-mysuru-pilot-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 60
    JWT_REFRESH_EXPIRY_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:8081"

    OSM_DATA_PATH: str = str(ROOT_DIR / "data" / "osm" / "mysuru_pilot.json")
    OSRM_BASE_URL: str = "http://localhost:5000"
    MAP_TILE_URL: str = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
    MAP_ATTRIBUTION: str = "© OpenStreetMap contributors, © CARTO"

    TOMTOM_API_KEY: str = ""
    HERE_API_KEY: str = ""
    TRAFFIC_PROVIDER: str = "simulation"

    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CREDENTIALS_PATH: str = ""

    GPS_UPDATE_INTERVAL: float = 15.0
    SIMULATION_SPEED: float = 1.0
    ETA_DELAY_THRESHOLD: int = 300
    NOTIFICATION_COOLDOWN: int = 600
    GPS_STALE_THRESHOLD_SECONDS: int = 45

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith(("postgresql", "postgres://"))

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
