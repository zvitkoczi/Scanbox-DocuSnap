"""Centralized configuration, read from environment variables.

Inside a Home Assistant add-on, HA_URL/HA_TOKEN are normally derived from the
Supervisor environment (SUPERVISOR_TOKEN, http://supervisor/core). For local
development, point HA_URL at a real Home Assistant instance and HA_TOKEN at a
long-lived access token.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    # Home Assistant connection
    ha_url: str = "http://supervisor/core"
    ha_token: str = ""

    # AI Task entities (configured by the user inside Home Assistant's own UI;
    # we only need to know *which* entity to target for each kind of job).
    ai_task_entity_document: str = ""
    ai_task_entity_meter: str = ""

    # Calendar used for action-item events created from documents.
    calendar_entity: str = "calendar.dokumentum_teendok"

    # Public base URL used to build deep links back into this app
    # (e.g. from a calendar event description). Example:
    # https://ha.example.com/api/hassio_ingress/<token>
    app_base_url: str = "http://localhost:5173"

    # Storage locations.
    # data_dir: private add-on storage (SQLite db, thumbnails).
    # media_dir: shared Home Assistant /media folder (so originals can be
    # referenced as media-source:// attachments for ai_task.generate_data).
    data_dir: Path = Path("./data")
    media_dir: Path = Path("./data/media")
    media_source_prefix: str = "media-source://media_source/local/documenthandling"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def images_dir(self) -> Path:
        return self.media_dir / "images"

    @property
    def thumbnails_dir(self) -> Path:
        return self.data_dir / "thumbnails"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.images_dir.mkdir(parents=True, exist_ok=True)
    settings.thumbnails_dir.mkdir(parents=True, exist_ok=True)
    return settings
