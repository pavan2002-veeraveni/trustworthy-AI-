"""Environment-based settings. Secrets come only from the environment or an untracked .env."""
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: str = "development"  # development | staging | production
    database_url: str = "postgresql+psycopg://tgai:tgai@localhost:5432/tgai"
    llm_provider: str = "auto"  # auto | openai | mock
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    temperature: float = 0.3
    chunk_size: int = 600
    top_k: int = 4
    grounding_gate: bool = True
    critic_enabled: bool = True
    mock_faults: bool = True
    max_upload_bytes: int = 200_000
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    rate_limit_per_minute: int = 60
    jwt_secret_key: SecretStr = Field(default_factory=lambda: SecretStr(secrets.token_urlsafe(48)))
    access_token_expire_minutes: int = 1440
    seed_demo_users: bool = False
    demo_admin_password: SecretStr | None = None
    demo_developer_password: SecretStr | None = None
    demo_enduser_password: SecretStr | None = None
    traces_dir: Path = BACKEND_DIR / "traces"
    corpus_dir: Path = BACKEND_DIR / "corpus"

    @property
    def resolved_provider(self) -> str:
        if self.llm_provider != "auto":
            return self.llm_provider
        key = self.openai_api_key
        return "openai" if key and key.get_secret_value().strip() else "mock"


@lru_cache
def get_settings() -> Settings:
    return Settings()
