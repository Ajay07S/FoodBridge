from collections.abc import Generator
import logging

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base class for all SQLAlchemy ORM models."""


def build_engine(
    database_url: str | None = None,
    *,
    echo: bool | None = None,
    pool_size: int | None = None,
    max_overflow: int | None = None,
    pool_timeout: int | None = None,
    pool_recycle: int | None = None,
    connect_timeout: int | None = None,
) -> Engine:
    """Build a configured SQLAlchemy engine for PostgreSQL or SQLite."""
    url = database_url or settings.DATABASE_URL
    connect_args: dict = {}
    engine_kwargs: dict = {
        "echo": settings.DB_ECHO if echo is None else echo,
        "pool_pre_ping": True,
        "future": True,
    }

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        connect_args["connect_timeout"] = (
            settings.DB_CONNECT_TIMEOUT if connect_timeout is None else connect_timeout
        )
        engine_kwargs["pool_size"] = settings.DB_POOL_SIZE if pool_size is None else pool_size
        engine_kwargs["max_overflow"] = (
            settings.DB_MAX_OVERFLOW if max_overflow is None else max_overflow
        )
        engine_kwargs["pool_timeout"] = (
            settings.DB_POOL_TIMEOUT if pool_timeout is None else pool_timeout
        )
        engine_kwargs["pool_recycle"] = (
            settings.DB_POOL_RECYCLE if pool_recycle is None else pool_recycle
        )

    db_engine = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(db_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return db_engine


engine: Engine = build_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure it is closed afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(target_engine: Engine | None = None) -> tuple[bool, str | None]:
    """Attempt a lightweight SELECT 1 query to check database connectivity.

    Returns (is_connected, error_message). Never raises so health checks can
    report status cleanly without crashing the API.
    """
    db_engine = target_engine or engine
    try:
        with db_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Database connectivity check failed: %s", exc)
        return False, type(exc).__name__
