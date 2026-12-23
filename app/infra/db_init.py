import asyncio
from pathlib import Path

import asyncpg

from app.core.config import settings
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)

# 容器内镜像路径：/app/deploy/postgres/init；本地开发为项目根目录下同路径
INIT_SQL_DIR = Path(__file__).resolve().parents[2] / "deploy" / "postgres" / "init"


async def init_database(max_attempts: int = 10, retry_interval: float = 3.0) -> None:
    """按文件名顺序执行 deploy/postgres/init 下的幂等初始化 SQL。"""
    conninfo = settings.db.build_url("postgresql")

    conn: asyncpg.Connection | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            conn = await asyncpg.connect(conninfo)
            break
        except (OSError, asyncpg.PostgresError) as exc:
            if attempt == max_attempts:
                raise
            logger.warning(
                "数据库尚未就绪，等待重试",
                attempt=attempt,
                max_attempts=max_attempts,
                error=str(exc),
            )
            await asyncio.sleep(retry_interval)

    assert conn is not None
    try:
        sql_files = sorted(INIT_SQL_DIR.glob("*.sql"))
        if not sql_files:
            logger.warning("未找到数据库初始化脚本", sql_dir=str(INIT_SQL_DIR))
            return
        for sql_file in sql_files:
            logger.info("执行数据库初始化脚本", script=sql_file.name)
            # asyncpg 的 execute 使用 simple query 协议，支持一次执行多条 SQL
            await conn.execute(sql_file.read_text(encoding="utf-8"))
        logger.info("数据库初始化完成", scripts=len(sql_files))
    finally:
        await conn.close()


def main() -> None:
    configure_logging(settings.logging.level)
    asyncio.run(init_database())


if __name__ == "__main__":
    main()
