from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str):
    is_sqlite = database_url.startswith("sqlite")
    connect_args: dict[str, Any] = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(database_url, connect_args=connect_args, future=True)

    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            # SQLite 默认关闭外键级联删除，必须显式开启
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return eng


engine = build_engine(settings.resolved_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _run_lightweight_migrations(target_engine) -> None:
    """
    轻量幂等列迁移（v0.1 暂不引入 Alembic）：
    确保已存在的本地 SQLite / PostgreSQL 库自动补齐新增列而不丢失数据。
    """
    from sqlalchemy import inspect, text

    inspector = inspect(target_engine)
    tables = set(inspector.get_table_names())
    if "patches" in tables:
        cols = {col["name"] for col in inspector.get_columns("patches")}
        if "release_stage" not in cols:
            with target_engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE patches ADD COLUMN release_stage TEXT NOT NULL DEFAULT 'current'")
                )
    if "change_items" in tables:
        cols = {col["name"] for col in inspector.get_columns("change_items")}
        if "source_block_ids_json" not in cols:
            with target_engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE change_items ADD COLUMN source_block_ids_json TEXT NOT NULL DEFAULT '[]'")
                )
    if "parse_jobs" in tables:
        cols = {col["name"] for col in inspector.get_columns("parse_jobs")}
        if "audit_json" not in cols:
            with target_engine.begin() as conn:
                conn.execute(text("ALTER TABLE parse_jobs ADD COLUMN audit_json TEXT"))


def init_db(target_engine=None) -> None:
    from app import models  # noqa: F401 确保 ORM 表已注册到 Base.metadata

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    _run_lightweight_migrations(eng)


def get_db() -> Generator[Session, None, None]:
    """FastAPI 依赖注入：每个 HTTP 请求独占一个数据库会话，结束时自动关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
