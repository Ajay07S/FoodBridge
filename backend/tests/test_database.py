import pytest
from sqlalchemy import Engine, create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import session as db_session_module
from tests.conftest import IsolatedBase, SampleFoundationItem


def test_database_connectivity_with_isolated_engine(test_engine: Engine) -> None:
    connected, error = db_session_module.check_database_connection(test_engine)
    assert connected is True
    assert error is None

    with test_engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
    assert result == 1


def test_check_database_connection_reports_failure_gracefully(tmp_path) -> None:  # type: ignore[no-untyped-def]
    missing_parent = tmp_path / "nonexistent_dir" / "nested" / "db.sqlite3"
    broken_engine = create_engine(f"sqlite:///{missing_parent}")
    try:
        connected, error = db_session_module.check_database_connection(broken_engine)
    finally:
        broken_engine.dispose()

    assert connected is False
    assert error == "OperationalError"


def test_get_db_yields_and_closes_session(
    test_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed = {"flag": False}
    real_session = test_session_factory()
    original_close = real_session.close

    def _tracked_close() -> None:
        closed["flag"] = True
        original_close()

    real_session.close = _tracked_close  # type: ignore[method-assign]
    monkeypatch.setattr(db_session_module, "SessionLocal", lambda: real_session)

    gen = db_session_module.get_db()
    yielded = next(gen)
    assert yielded is real_session
    assert closed["flag"] is False
    assert yielded.execute(text("SELECT 1")).scalar_one() == 1

    with pytest.raises(StopIteration):
        next(gen)
    assert closed["flag"] is True


def test_sqlalchemy_model_metadata_and_constraints(test_engine: Engine) -> None:
    assert "phase1_sample_items" in IsolatedBase.metadata.tables
    inspector = inspect(test_engine)
    assert "phase1_sample_items" in inspector.get_table_names()

    columns = {col["name"]: col for col in inspector.get_columns("phase1_sample_items")}
    assert {"id", "name", "category", "quantity", "is_active", "created_at"}.issubset(
        columns.keys()
    )
    assert columns["name"]["nullable"] is False
    assert columns["category"]["nullable"] is False
    assert columns["quantity"]["nullable"] is False


def test_crud_create_read_update_delete(db_session: Session) -> None:
    # Create
    item = SampleFoundationItem(
        name="Fresh Bread Loaves",
        category="Bakery",
        quantity=25,
        is_active=True,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    assert item.id is not None
    assert item.created_at is not None

    # Read
    fetched = db_session.execute(
        select(SampleFoundationItem).where(SampleFoundationItem.id == item.id)
    ).scalar_one()
    assert fetched.name == "Fresh Bread Loaves"
    assert fetched.category == "Bakery"
    assert fetched.quantity == 25
    assert fetched.is_active is True

    # Update
    fetched.quantity = 18
    fetched.is_active = False
    db_session.commit()
    db_session.refresh(fetched)
    assert fetched.quantity == 18
    assert fetched.is_active is False

    # Delete
    db_session.delete(fetched)
    db_session.commit()
    deleted = db_session.get(SampleFoundationItem, item.id)
    assert deleted is None


def test_crud_enforces_unique_and_check_constraints(db_session: Session) -> None:
    first = SampleFoundationItem(name="Cooked Rice Tray", category="Prepared Meal", quantity=10)
    db_session.add(first)
    db_session.commit()

    duplicate = SampleFoundationItem(name="Cooked Rice Tray", category="Prepared Meal", quantity=5)
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    negative = SampleFoundationItem(name="Negative Apples", category="Produce", quantity=-3)
    db_session.add(negative)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Session remains usable after rollback and only valid row exists
    rows = db_session.execute(select(SampleFoundationItem)).scalars().all()
    assert len(rows) == 1
    assert rows[0].name == "Cooked Rice Tray"


def test_database_state_is_isolated_between_tests(db_session: Session) -> None:
    rows = db_session.execute(select(SampleFoundationItem)).scalars().all()
    assert rows == []
