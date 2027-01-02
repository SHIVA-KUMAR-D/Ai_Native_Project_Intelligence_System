from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_url: str
    gemini_api_key: str
    gemini_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    cors_allowed_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def use_asyncpg_driver(cls, value: str) -> str:
        if value.startswith("postgres://"):
            value = value.replace("postgres://", "postgresql+asyncpg://", 1)
        elif value.startswith("postgresql://"):
            value = value.replace("postgresql://", "postgresql+asyncpg://", 1)
        elif value.startswith("postgresql+psycopg://"):
            value = value.replace(
                "postgresql+psycopg://", "postgresql+asyncpg://", 1
            )
        parts = urlsplit(value)
        query_params = parse_qsl(parts.query, keep_blank_values=True)
        ssl_value = next(
            (item for key, item in query_params if key.lower() == "ssl"),
            None,
        )
        if ssl_value is None:
            ssl_value = next(
                (item for key, item in query_params if key.lower() == "sslmode"),
                None,
            )
        query = [
            (key, item)
            for key, item in query_params
            if key.lower() not in {"channel_binding", "sslmode", "ssl"}
        ]
        if ssl_value is not None:
            query.append(("ssl", ssl_value))
        return urlunsplit(parts._replace(query=urlencode(query)))

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
