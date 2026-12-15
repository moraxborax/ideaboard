from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV) if ROOT_ENV.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://app:ideaboard_local_dev_pw@localhost:5432/ideaboard"

    jwt_secret: str = "ideaboard-local-dev-jwt-secret-change-in-prod-9f8e7d6c5b4a"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080
    cookie_name: str = "ideaboard_session"
    cookie_secure: bool = False
    oauth_state_cookie_name: str = "ideaboard_oauth_state"

    github_client_id: str = ""
    github_client_secret: str = ""
    github_redirect_uri: str = ""

    embedding_model: str = "Qwen/Qwen3-Embedding-4B"
    embedding_dim: int = 1024
    embedding_device: str = "auto"
    embedding_dtype: str = "auto"
    embedding_api_base_url: str = ""
    embedding_api_key: str = ""

    goldilocks_min_sim: float = 0.45
    goldilocks_max_sim: float = 0.80
    goldilocks_sweet_spot: float = 0.62

    frontend_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
