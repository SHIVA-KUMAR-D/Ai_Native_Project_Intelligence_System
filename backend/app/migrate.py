import asyncio
from pathlib import Path

import asyncpg

from app.config import settings


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


async def main() -> None:
    dsn = settings.database_url.replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    connection = await asyncpg.connect(dsn)
    try:
        migrations = sorted(MIGRATIONS_DIR.glob("*.sql"))
        for migration in migrations:
            await connection.execute(migration.read_text(encoding="utf-8"))
    finally:
        await connection.close()
    print(f"Applied {len(migrations)} database migrations.")


if __name__ == "__main__":
    asyncio.run(main())
