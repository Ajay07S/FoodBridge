from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.session import build_engine
from app.models import (
    ActivityLog,
    AssignmentStatus,
    DietaryType,
    Dispute,
    DisputeStatus,
    DonationImage,
    DonationRequest,
    DonationRequestStatus,
    DonationStatus,
    DonorProfile,
    FoodDonation,
    FoodSafetyRecord,
    NGOProfile,
    Notification,
    Organization,
    OrganizationStatus,
    OrganizationType,
    OrganizationVerification,
    PickupAssignment,
    PickupVerification,
    Role,
    RoleName,
    SafetyRiskLevel,
    StorageRequirement,
    User,
    UserPreference,
    VehicleType,
    VerificationStatus,
    VolunteerProfile,
)

EXPECTED_TABLES = {
    "roles",
    "organizations",
    "users",
    "refresh_tokens",
    "donor_profiles",
    "ngo_profiles",
    "volunteer_profiles",
    "organization_verifications",
    "user_preferences",
    "food_donations",
    "donation_images",
    "donation_requests",
    "food_safety_records",
    "pickup_assignments",
    "pickup_verifications",
    "notifications",
    "activity_logs",
    "disputes",
}


def test_postgresql_engine_pooling_configuration() -> None:
    pg_engine = build_engine(
        "postgresql+psycopg2://postgres:postgres@localhost:5432/foodloop",
        pool_size=7,
        max_overflow=14,
        pool_timeout=25,
        pool_recycle=900,
        connect_timeout=4,
    )
    try:
        assert pg_engine.dialect.name == "postgresql"
        assert pg_engine.pool.size() == 7
        assert pg_engine.pool._max_overflow == 14  # type: ignore[attr-defined]
        assert pg_engine.pool._timeout == 25  # type: ignore[attr-defined]
        assert pg_engine.pool._recycle == 900  # type: ignore[attr-defined]
        assert pg_engine.pool._pre_ping is True  # type: ignore[attr-defined]
    finally:
        pg_engine.dispose()


def test_alembic_upgrade_downgrade_cycle(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_cycle.sqlite3"
    db_url = f"sqlite:///{db_file.as_posix()}"
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.cmd_opts = type("CmdOpts", (), {"x": [f"db_url={db_url}"]})()

    # Upgrade to head
    command.upgrade(alembic_cfg, "head")
    eng = build_engine(db_url)
    try:
        tables_after_upgrade = set(inspect(eng).get_table_names())
        assert EXPECTED_TABLES.issubset(tables_after_upgrade)

        # Downgrade to base
        command.downgrade(alembic_cfg, "base")
        tables_after_downgrade = set(inspect(eng).get_table_names())
        assert EXPECTED_TABLES.isdisjoint(tables_after_downgrade)

        # Re-upgrade to head cleanly
        command.upgrade(alembic_cfg, "head")
        tables_after_reupgrade = set(inspect(eng).get_table_names())
        assert EXPECTED_TABLES.issubset(tables_after_reupgrade)
    finally:
        eng.dispose()


def test_all_domain_models_and_relationships(phase2_db: Session) -> None:
    now = datetime.now(timezone.utc)
    donor_role = phase2_db.execute(select(Role).where(Role.name == RoleName.DONOR)).scalar_one()
    ngo_role = phase2_db.execute(select(Role).where(Role.name == RoleName.NGO)).scalar_one()
    vol_role = phase2_db.execute(select(Role).where(Role.name == RoleName.VOLUNTEER)).scalar_one()

    donor_org = Organization(
        name="Green Kitchen",
        organization_type=OrganizationType.RESTAURANT,
        address_line="10 MG Road",
        city="Bengaluru",
        status=OrganizationStatus.VERIFIED,
    )
    ngo_org = Organization(
        name="Care Food Bank",
        organization_type=OrganizationType.FOOD_BANK,
        address_line="25 Residency Rd",
        city="Bengaluru",
        status=OrganizationStatus.VERIFIED,
    )
    phase2_db.add_all([donor_org, ngo_org])
    phase2_db.flush()

    donor_profile = DonorProfile(
        organization_id=donor_org.id,
        cuisine_types="South Indian",
        average_daily_surplus_kg=Decimal("18.50"),
    )
    ngo_profile = NGOProfile(
        organization_id=ngo_org.id,
        storage_capacity_kg=Decimal("250.00"),
        has_cold_storage=True,
        has_transport_vehicle=True,
        serving_capacity_meals=500,
    )
    donor_user = User(
        email="rel-donor@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="Donor One",
        role_id=donor_role.id,
        organization_id=donor_org.id,
    )
    ngo_user = User(
        email="rel-ngo@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="NGO One",
        role_id=ngo_role.id,
        organization_id=ngo_org.id,
    )
    vol_user = User(
        email="rel-vol@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="Volunteer One",
        role_id=vol_role.id,
    )
    phase2_db.add_all([donor_profile, ngo_profile, donor_user, ngo_user, vol_user])
    phase2_db.flush()

    phase2_db.add_all(
        [
            VolunteerProfile(user_id=vol_user.id, vehicle_type=VehicleType.VAN, max_load_kg=Decimal("80")),
            UserPreference(user_id=donor_user.id, timezone="Asia/Kolkata"),
            OrganizationVerification(
                organization_id=ngo_org.id,
                submitted_by_id=ngo_user.id,
                status=VerificationStatus.APPROVED,
            ),
        ]
    )

    donation = FoodDonation(
        donor_id=donor_user.id,
        organization_id=donor_org.id,
        batch_code="FL-BATCH-001",
        title="Vegetable Pulao Trays",
        category="Prepared Meals",
        quantity=Decimal("30.00"),
        remaining_quantity=Decimal("30.00"),
        unit="kg",
        dietary_type=DietaryType.VEGETARIAN,
        storage_requirement=StorageRequirement.HOT_HOLD,
        prepared_at=now - timedelta(hours=1),
        expires_at=now + timedelta(hours=4),
        pickup_window_start=now,
        pickup_window_end=now + timedelta(hours=3),
        pickup_address="10 MG Road",
        city="Bengaluru",
        status=DonationStatus.PUBLISHED,
    )
    phase2_db.add(donation)
    phase2_db.flush()

    image = DonationImage(
        donation_id=donation.id,
        file_url="https://example.com/pulao.jpg",
        is_primary=True,
        uploaded_by_id=donor_user.id,
    )
    req = DonationRequest(
        donation_id=donation.id,
        ngo_org_id=ngo_org.id,
        requested_by_id=ngo_user.id,
        requested_quantity=Decimal("15.00"),
        status=DonationRequestStatus.APPROVED,
    )
    safety = FoodSafetyRecord(
        donation_id=donation.id,
        verified_by_id=donor_user.id,
        temperature_celsius=Decimal("64.5"),
        human_verification_confirmed=True,
        risk_level=SafetyRiskLevel.LOW,
    )
    phase2_db.add_all([image, req, safety])
    phase2_db.flush()

    assignment = PickupAssignment(
        donation_id=donation.id,
        request_id=req.id,
        volunteer_id=vol_user.id,
        status=AssignmentStatus.ACCEPTED,
        estimated_distance_km=Decimal("4.20"),
    )
    phase2_db.add(assignment)
    phase2_db.flush()

    qr = PickupVerification(
        assignment_id=assignment.id,
        donation_id=donation.id,
        qr_token_hash="sha256-unique-token-hash-001",
        expires_at=now + timedelta(hours=2),
    )
    notif = Notification(
        user_id=ngo_user.id,
        notification_type="REQUEST_APPROVED",
        title="Approved",
        message="Your request was approved",
        entity_type="donation",
        entity_id=donation.id,
    )
    log = ActivityLog(
        actor_user_id=donor_user.id,
        organization_id=donor_org.id,
        action="DONATION_PUBLISHED",
        entity_type="food_donation",
        entity_id=donation.id,
    )
    dispute = Dispute(
        donation_id=donation.id,
        reported_by_id=ngo_user.id,
        against_org_id=donor_org.id,
        reason="Delayed pickup",
        description="Pickup window shifted unexpectedly",
        status=DisputeStatus.OPEN,
    )
    phase2_db.add_all([qr, notif, log, dispute])
    phase2_db.commit()

    phase2_db.refresh(donation)
    assert len(donation.images) == 1
    assert len(donation.requests) == 1
    assert len(donation.safety_records) == 1
    assert donation.pickup_assignments[0].verification is not None
    assert donor_org.donor_profile is not None
    assert ngo_org.ngo_profile is not None
    assert vol_user.volunteer_profile is not None


def test_unique_foreign_key_and_check_constraints(phase2_db: Session) -> None:
    donor_role = phase2_db.execute(select(Role).where(Role.name == RoleName.DONOR)).scalar_one()

    # Duplicate email unique constraint
    u1 = User(
        email="dup@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="User A",
        role_id=donor_role.id,
    )
    phase2_db.add(u1)
    phase2_db.commit()

    u2 = User(
        email="dup@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="User B",
        role_id=donor_role.id,
    )
    phase2_db.add(u2)
    with pytest.raises(IntegrityError):
        phase2_db.commit()
    phase2_db.rollback()

    # Foreign key constraint enforced
    bad_fk_user = User(
        email="badfk@example.com",
        password_hash=hash_password("Passw0rd1"),
        full_name="Bad FK",
        role_id=99999,
    )
    phase2_db.add(bad_fk_user)
    with pytest.raises(IntegrityError):
        phase2_db.commit()
    phase2_db.rollback()

    # Check constraint: remaining_quantity <= quantity and quantity > 0
    org = Organization(
        name="Constraint Bakery",
        organization_type=OrganizationType.BAKERY,
        address_line="1 Main St",
        city="Pune",
    )
    phase2_db.add(org)
    phase2_db.flush()
    now = datetime.now(timezone.utc)
    bad_donation = FoodDonation(
        donor_id=u1.id,
        organization_id=org.id,
        batch_code="BAD-QTY-01",
        title="Bread",
        category="Bakery",
        quantity=Decimal("10.00"),
        remaining_quantity=Decimal("15.00"),
        unit="kg",
        prepared_at=now,
        expires_at=now + timedelta(hours=3),
        pickup_window_start=now,
        pickup_window_end=now + timedelta(hours=2),
        pickup_address="1 Main St",
        city="Pune",
    )
    phase2_db.add(bad_donation)
    with pytest.raises(IntegrityError):
        phase2_db.commit()
    phase2_db.rollback()
