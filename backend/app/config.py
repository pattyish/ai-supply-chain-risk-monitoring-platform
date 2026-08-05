"""Application settings, loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # General
    app_name: str = "SupplyGuard"
    environment: str = "local"
    log_level: str = "INFO"

    # Database
    database_url: str = f"sqlite+aiosqlite:///{(DATA_DIR / 'signalone.db').as_posix()}"

    # Demo auth: every seeded user (see app/seed/seed_demo_data.py) shares this
    # one password, for demo convenience - not a production auth model.
    demo_password: str = "supplyguard-demo"

    # Anthropic
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    # NLP pillar
    rss_sources_path: Path = DATA_DIR / "rss_sources.yaml"
    nlp_poll_interval_seconds: int = 120

    # Forecasting pillar
    synthetic_data_path: Path = DATA_DIR / "synthetic_supply_chain.csv"
    forecasting_check_interval_seconds: int = 90

    # Vision pillar
    sample_video_dir: Path = DATA_DIR / "sample_video"
    vision_frame_interval_seconds: float = 3.0

    # Macro conditions (Delay Forecasting enrichment) - real NOAA/National
    # Weather Service alerts near a lane's destination facility, cited in a
    # forecast event's description rather than shown as their own pillar.
    macro_check_interval_seconds: int = 900
    noaa_alerts_base_url: str = "https://api.weather.gov"
    portwatch_base_url: str = (
        "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/Daily_Ports_Data/FeatureServer/0"
    )

    # CORS (frontend dev server). Vite bumps to 5174/5175/... when 5173 is
    # already taken, so a small range is whitelisted rather than just 5173.
    cors_origins: list[str] = [
        f"http://{host}:{port}"
        for host in ("localhost", "127.0.0.1")
        for port in range(5173, 5178)
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
