"""Application configuration via pydantic-settings."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


def _get_db_url() -> str:
    """Resolve DB URL: env var > coze workload identity > fallback. Always uses asyncpg."""
    url = os.getenv("PGDATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        try:
            from coze_workload_identity import Client

            client = Client()
            env_vars = client.get_project_env_vars()
            client.close()
            for ev in env_vars:
                if ev.key == "PGDATABASE_URL":
                    url = ev.value
        except Exception:
            pass
    if not url:
        url = "postgresql://postgres:postgres@localhost:5432/postgres"
    # Normalize: remove +asyncpg if already there
    url = url.replace("postgresql+asyncpg://", "postgresql://")
    # asyncpg uses 'ssl' instead of 'sslmode' in query params
    url = url.replace("sslmode=require", "ssl=require")
    # Remove channel_binding which asyncpg doesn't support
    url = url.replace("&channel_binding=require", "")
    url = url.replace("channel_binding=require&", "")
    url = url.replace("channel_binding=require", "")
    # Add asyncpg driver
    url = url.replace("postgresql://", "postgresql+asyncpg://")
    return url


def _get_supabase_creds() -> tuple[str, str, str]:
    """Resolve Supabase credentials from env or workload identity."""
    url = os.getenv("COZE_SUPABASE_URL", "")
    anon_key = os.getenv("COZE_SUPABASE_ANON_KEY", "")
    service_key = os.getenv("COZE_SUPABASE_SERVICE_ROLE_KEY", "")
    if url and anon_key:
        return url, anon_key, service_key
    try:
        from coze_workload_identity import Client

        client = Client()
        env_vars = client.get_project_env_vars()
        client.close()
        for ev in env_vars:
            if ev.key == "COZE_SUPABASE_URL":
                url = ev.value
            elif ev.key == "COZE_SUPABASE_ANON_KEY":
                anon_key = ev.value
            elif ev.key == "COZE_SUPABASE_SERVICE_ROLE_KEY":
                service_key = ev.value
    except Exception:
        pass
    return url, anon_key, service_key


_supabase_url, _supabase_anon_key, _supabase_service_key = _get_supabase_creds()


class Settings(BaseSettings):
    """Central application settings."""

    # ── Database ──
    database_url: str = Field(default_factory=_get_db_url)
    database_url_sync: str = ""

    # ── Supabase ──
    supabase_url: str = _supabase_url
    supabase_anon_key: str = _supabase_anon_key
    supabase_service_key: str = _supabase_service_key

    # ── Security ──
    encryption_key: str = os.getenv("ENCRYPTION_KEY", "xuanjing-quant-v1-default-key-32b!")

    # ── Redis / Celery ──
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    celery_broker_url: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    celery_result_backend: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

    # ── Server ──
    api_port: int = int(os.getenv("API_PORT", "8000"))
    debug: bool = os.getenv("DEBUG", "true").lower() == "true"

    # ── Paper trading defaults ──
    paper_initial_balance: float = 100000.0
    paper_fee_rate: float = 0.001

    def model_post_init(self, __context: object) -> None:
        if not self.database_url_sync:
            sync_url = self.database_url.replace("+asyncpg", "")
            # Restore sslmode for psycopg2
            sync_url = sync_url.replace("ssl=require", "sslmode=require")
            self.database_url_sync = sync_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
