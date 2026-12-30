from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Engine,
    Integer,
    String,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.rate_limit import auth_rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import session as db_session_module
from app.database.init_db import seed_roles
from app.database.session import Base as AppBase
from app.models import RoleName, User
from app.repositories.user_repository import RoleRepository, UserRepository
from app.services import health_service
from main import create_app


class IsolatedBase(DeclarativeBase):
    """Isolated declarative base for Phase 1 foundation tests.

    Phase 2 will introduce real FoodBridge ORM models on app.database.session.Base.
    """


class SampleFoundationItem(IsolatedBase):
    """Minimal relational model used to verify SQLAlchemy mapping and CRUD in Phase 1."""

    __tablename__ = "phase1_sample_items"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_phase1_sample_items_quantity_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


@pytest.fixture(scope="session")
def test_db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("foodbridge_test_db") / "test_foodbridge.sqlite3"


@pytest.fixture(scope="session")
def test_engine(test_db_path: Path) -> Generator[Engine, None, None]:
    """Create an isolated temporary SQLite engine with foreign keys enabled."""
    engine = create_engine(
        f"sqlite:///{test_db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_pragmas(dbapi_connection, _) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    IsolatedBase.metadata.create_all(bind=engine)
    yield engine
    IsolatedBase.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def test_session_factory(test_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


@pytest.fixture
def db_session(
    test_engine: Engine,
    test_session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Provide an isolated SQLAlchemy session and clean all rows after each test."""
    session = test_session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with test_engine.begin() as conn:
            for table in reversed(IsolatedBase.metadata.sorted_tables):
                conn.execute(table.delete())


@pytest.fixture
def isolated_client(
    test_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test engine for health checks."""
    monkeypatch.setattr(health_service, "engine", test_engine)
    monkeypatch.setattr(
        health_service,
        "check_database_connection",
        lambda: db_session_module.check_database_connection(test_engine),
    )
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def degraded_db_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """FastAPI TestClient simulating an unreachable database cleanly."""
    def _failing_check() -> tuple[bool, str | None]:
        return False, "OperationalError"

    monkeypatch.setattr(health_service, "check_database_connection", _failing_check)
    app = create_app()
    with TestClient(app) as client:
        yield client


# ---------------------------------------------------------------------------
# Phase 2 isolated database and authenticated API fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def phase2_engine(tmp_path_factory: pytest.TempPathFactory) -> Generator[Engine, None, None]:
    """Isolated SQLite engine containing the full 18-table FoodLoop schema."""
    db_file = tmp_path_factory.mktemp("foodloop_phase2_db") / "phase2.sqlite3"
    engine = db_session_module.build_engine(f"sqlite:///{db_file.as_posix()}")
    AppBase.metadata.create_all(bind=engine)
    yield engine
    AppBase.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def phase2_db(phase2_engine: Engine) -> Generator[Session, None, None]:
    """Clean Phase 2 session with the 5 RBAC roles pre-seeded."""
    factory = sessionmaker(
        bind=phase2_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = factory()
    seed_roles(session)
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with phase2_engine.connect() as conn:
            # SQLite ignores PRAGMA foreign_keys changes inside an active transaction,
            # so delete in reverse FK dependency order with foreign_keys remaining ON.
            for table in reversed(AppBase.metadata.sorted_tables):
                conn.execute(table.delete())
            conn.commit()


@pytest.fixture
def api_client(
    phase2_engine: Engine,
    phase2_db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient backed by the isolated Phase 2 database."""
    auth_rate_limiter.reset()
    monkeypatch.setattr(health_service, "engine", phase2_engine)
    monkeypatch.setattr(
        health_service,
        "check_database_connection",
        lambda: db_session_module.check_database_connection(phase2_engine),
    )

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield phase2_db

    app.dependency_overrides[db_session_module.get_db] = _override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    auth_rate_limiter.reset()


@pytest.fixture
def seeded_users(phase2_db: Session) -> dict[RoleName, tuple[User, dict[str, str]]]:
    """Create one active user per RBAC role and return (user, auth_headers)."""
    role_repo = RoleRepository(phase2_db)
    user_repo = UserRepository(phase2_db)
    result: dict[RoleName, tuple[User, dict[str, str]]] = {}

    for role_name in RoleName:
        role = role_repo.get_or_create(role_name)
        user = user_repo.create(
            email=f"{role_name.value.lower()}@foodloop.test",
            password_hash=hash_password("TestPass123"),
            full_name=f"Test {role_name.value.title()}",
            role_id=role.id,
            is_verified=True,
        )
        token, _ = create_access_token(
            subject=user.id,
            role=role_name.value,
            organization_id=user.organization_id,
        )
        phase2_db.commit()
        loaded = user_repo.get_by_id(user.id)
        assert loaded is not None
        result[role_name] = (loaded, {"Authorization": f"Bearer {token}"})

    return result
