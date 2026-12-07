import os
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession, create_async_engine

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """极简 .env 解析: 每行 KEY=VALUE, 支持 # 注释与成对引号。

    不引入 python-dotenv, 保持零额外依赖。
    已存在的环境变量优先(服务器上由 systemd Environment= 注入), 不会被 .env 覆盖。
    """
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


# 本地开发: 读 头条后端/.env (已加入 .gitignore, 不进版本库)
# 服务器部署: 由 systemd 的 Environment= 注入, 不需要 .env
_load_env_file(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "缺少环境变量 DATABASE_URL。\n"
        f"请把 {BASE_DIR / '.env.example'} 复制为 .env 并填写数据库账号密码后重试。"
    )
SQL_ECHO = os.getenv("SQL_ECHO", "false").lower() in ("1", "true", "yes", "on")
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))

async_engine = create_async_engine(
    DATABASE_URL,
    echo=SQL_ECHO,          # 输出 SQL 日志，生产用 SQL_ECHO=false 关掉
    pool_size=DB_POOL_SIZE,      # 连接池活跃连接数
    max_overflow=DB_MAX_OVERFLOW,  # 允许额外创建的连接数
    # 防 MySQL 8 小时 wait_timeout 之后取到已断开的连接：
    # 不开启会在空闲一段时间后报 "MySQL server has gone away"
    pool_pre_ping=True,
    pool_recycle=3600,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,  # 提交后会话不过期, 不会重新查询数据库
)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session          # 返回数据库会话给路由处理函数
            await session.commit()  # 提交事务
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
