import pytest
from sqlalchemy.dialects.postgresql.asyncpg import PGDialect_asyncpg
from sqlalchemy.engine import make_url

from app.config import Settings


@pytest.mark.parametrize(
    ("query", "expected_ssl"),
    [
        ("sslmode=require&channel_binding=require", "require"),
        ("sslmode=require&ssl=verify-full", "verify-full"),
    ],
)
def test_normalizes_postgres_ssl_parameters(
    query: str,
    expected_ssl: str,
) -> None:
    normalized = Settings.use_asyncpg_driver(
        f"postgres://user:pass@host/db?{query}&application_name=test"
    )

    url = make_url(normalized)
    assert url.drivername == "postgresql+asyncpg"
    _, connect_args = PGDialect_asyncpg().create_connect_args(url)
    assert connect_args["ssl"] == expected_ssl
    assert "sslmode" not in connect_args
    assert "channel_binding" not in connect_args
