import asyncio
from pathlib import Path

import asyncpg

from app.config import settings


MIGRATION = Path(__file__).resolve().parents[1] / "migrations" / "001_stage3_4.sql"


async def main() -> None:
    dsn = settings.database_url.replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    connection = await asyncpg.connect(dsn)
    try:
        await connection.execute(MIGRATION.read_text(encoding="utf-8"))
    finally:
        await connection.close()
    print("Applied Stage 3-4 database migration.")


if __name__ == "__main__":
    asyncio.run(main())
