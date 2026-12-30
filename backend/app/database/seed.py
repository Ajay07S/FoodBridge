"""Idempotent demo seed script for FoodLoop presentations.

Usage (from backend/):
    python -m app.database.seed
"""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.init_db import seed_roles
from app.database.session import SessionLocal
from app.models import (
    AssignmentStatus,
    DietaryType,
    DonationRequest,
    DonationRequestStatus,
    DonationStatus,
    DonorProfile,
    FoodDonation,
    NGOProfile,
    Organization,
    OrganizationStatus,
    OrganizationType,
    OrganizationVerification,
    PickupAssignment,
    Role,
    RoleName,
    StorageRequirement,
    User,
    UserPreference,
    VehicleType,
    VerificationStatus,
    VolunteerProfile,
)
from app.models.mixins import utc_now


def _get_or_create_org(db: Session, name: str, **defaults) -> Organization:
    org = db.execute(select(Organization).where(Organization.name == name)).scalar_one_or_none()
    if org is not None:
        return org
    org = Organization(name=name, **defaults)
    db.add(org)
    db.flush()
    return org


def _get_or_create_user(
    db: Session,
    email: str,
    *,
    password: str,
    full_name: str,
    role_name: RoleName,
    organization_id: int | None = None,
    phone: str | None = None,
    is_verified: bool = True,
) -> User:
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is not None:
        return user
    role = db.execute(select(Role).where(Role.name == role_name)).scalar_one()
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone=phone,
        role_id=role.id,
        organization_id=organization_id,
        is_active=True,
        is_verified=is_verified,
    )
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id, timezone="Asia/Kolkata"))
    db.flush()
    return user


def _get_or_create_donation(db: Session, batch_code: str, **defaults) -> FoodDonation:
    donation = db.execute(
        select(FoodDonation).where(FoodDonation.batch_code == batch_code)
    ).scalar_one_or_none()
    if donation is not None:
        return donation
    donation = FoodDonation(batch_code=batch_code, **defaults)
    db.add(donation)
    db.flush()
    return donation


def seed_demo_data(db: Session) -> None:
    """Populate realistic, clearly marked demo organizations, accounts, and records."""
    seed_roles(db)
    now = utc_now()

    # Organizations
    donor_org = _get_or_create_org(
        db,
        "Green Harvest Bistro (Demo)",
        organization_type=OrganizationType.RESTAURANT,
        description="Farm-to-table restaurant donating daily surplus prepared meals.",
        email="contact@greenharvest.demo",
        phone="+91-9876543210",
        address_line="14 Indiranagar 100ft Road",
        city="Bengaluru",
        state="Karnataka",
        postal_code="560038",
        latitude=Decimal("12.971599"),
        longitude=Decimal("77.594566"),
        status=OrganizationStatus.VERIFIED,
    )
    if db.execute(
        select(DonorProfile).where(DonorProfile.organization_id == donor_org.id)
    ).scalar_one_or_none() is None:
        db.add(
            DonorProfile(
                organization_id=donor_org.id,
                business_license_number="DEMO-FSSAI-2026-01",
                cuisine_types="Indian, Continental",
                default_pickup_instructions="Use rear kitchen entrance near loading bay.",
                average_daily_surplus_kg=Decimal("32.00"),
                contact_person="Rohan Mehta",
            )
        )

    ngo_org = _get_or_create_org(
        db,
        "Hope Community Kitchen (Demo)",
        organization_type=OrganizationType.NGO,
        description="Community food kitchen serving hot meals daily to families in need.",
        email="ops@hopekitchen.demo",
        phone="+91-9876501122",
        address_line="28 Koramangala 4th Block",
        city="Bengaluru",
        state="Karnataka",
        postal_code="560034",
        latitude=Decimal("12.935242"),
        longitude=Decimal("77.624532"),
        status=OrganizationStatus.VERIFIED,
    )
    if db.execute(
        select(NGOProfile).where(NGOProfile.organization_id == ngo_org.id)
    ).scalar_one_or_none() is None:
        db.add(
            NGOProfile(
                organization_id=ngo_org.id,
                registration_number="DEMO-NGO-KA-0091",
                storage_capacity_kg=Decimal("300.00"),
                has_cold_storage=True,
                has_transport_vehicle=True,
                accepted_food_categories="Prepared Meals, Bakery, Produce",
                serving_capacity_meals=450,
                service_radius_km=Decimal("15.00"),
                operating_hours="07:00 - 22:00",
                fulfillment_score=Decimal("92.00"),
            )
        )

    pending_ngo_org = _get_or_create_org(
        db,
        "City Care Shelter (Demo Pending)",
        organization_type=OrganizationType.FOOD_BANK,
        description="Night shelter applying for FoodLoop NGO verification.",
        email="verify@citycare.demo",
        phone="+91-9845009988",
        address_line="77 Jayanagar East End",
        city="Bengaluru",
        state="Karnataka",
        postal_code="560069",
        status=OrganizationStatus.PENDING,
    )

    # Demo Users
    admin_user = _get_or_create_user(
        db,
        "admin@foodloop.demo",
        password="Admin@12345",
        full_name="Meera Admin",
        role_name=RoleName.ADMIN,
        phone="+91-9000000001",
    )
    _get_or_create_user(
        db,
        "ops@foodloop.demo",
        password="Ops@12345",
        full_name="Vikram Ops",
        role_name=RoleName.OPERATIONS_MANAGER,
        phone="+91-9000000002",
    )
    donor_user = _get_or_create_user(
        db,
        "donor@foodloop.demo",
        password="Donor@12345",
        full_name="Rohan Donor",
        role_name=RoleName.DONOR,
        organization_id=donor_org.id,
        phone="+91-9876543210",
    )
    ngo_user = _get_or_create_user(
        db,
        "ngo@foodloop.demo",
        password="Ngo@12345",
        full_name="Priya NGO",
        role_name=RoleName.NGO,
        organization_id=ngo_org.id,
        phone="+91-9876501122",
    )
    pending_ngo_user = _get_or_create_user(
        db,
        "shelter@foodloop.demo",
        password="Ngo@12345",
        full_name="Arjun Shelter",
        role_name=RoleName.NGO,
        organization_id=pending_ngo_org.id,
        phone="+91-9845009988",
        is_verified=False,
    )
    volunteer_user = _get_or_create_user(
        db,
        "volunteer@foodloop.demo",
        password="Vol@12345",
        full_name="Asha Volunteer",
        role_name=RoleName.VOLUNTEER,
        phone="+91-9988776655",
    )
    if db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == volunteer_user.id)
    ).scalar_one_or_none() is None:
        db.add(
            VolunteerProfile(
                user_id=volunteer_user.id,
                vehicle_type=VehicleType.VAN,
                vehicle_plate="KA-03-FL-2026",
                max_load_kg=Decimal("120.00"),
                service_city="Bengaluru",
                service_radius_km=Decimal("20.00"),
                is_available=True,
                total_deliveries=1,
            )
        )

    # Pending verification for Admin demo
    if db.execute(
        select(OrganizationVerification).where(
            OrganizationVerification.organization_id == pending_ngo_org.id
        )
    ).scalar_one_or_none() is None:
        db.add(
            OrganizationVerification(
                organization_id=pending_ngo_org.id,
                submitted_by_id=pending_ngo_user.id,
                status=VerificationStatus.PENDING,
                document_reference="demo://citycare-trust-deed-2026.pdf",
                submission_notes="Registered charitable trust awaiting admin approval.",
            )
        )

    # Realistic Donations
    _get_or_create_donation(
        db,
        "FL-DEMO-1001",
        donor_id=donor_user.id,
        organization_id=donor_org.id,
        title="Fresh Vegetable Pulao & Raita Trays",
        description="Unserved buffet trays packed safely in food-grade stainless containers.",
        category="Prepared Meals",
        quantity=Decimal("25.00"),
        remaining_quantity=Decimal("25.00"),
        unit="kg",
        dietary_type=DietaryType.VEGETARIAN,
        allergens="Dairy (Raita)",
        storage_requirement=StorageRequirement.HOT_HOLD,
        prepared_at=now - timedelta(hours=1),
        expires_at=now + timedelta(hours=6),
        pickup_window_start=now,
        pickup_window_end=now + timedelta(hours=4),
        pickup_address="14 Indiranagar 100ft Road",
        city="Bengaluru",
        status=DonationStatus.PUBLISHED,
    )

    _get_or_create_donation(
        db,
        "FL-DEMO-1002",
        donor_id=donor_user.id,
        organization_id=donor_org.id,
        title="Artisan Sourdough & Wholewheat Loaves",
        description="Morning bakery surplus, sealed individually and stored cool and dry.",
        category="Bakery",
        quantity=Decimal("18.00"),
        remaining_quantity=Decimal("18.00"),
        unit="kg",
        dietary_type=DietaryType.VEGAN,
        allergens="Gluten / Wheat",
        storage_requirement=StorageRequirement.AMBIENT,
        prepared_at=now - timedelta(hours=2),
        expires_at=now + timedelta(hours=24),
        pickup_window_start=now,
        pickup_window_end=now + timedelta(hours=8),
        pickup_address="14 Indiranagar 100ft Road",
        city="Bengaluru",
        status=DonationStatus.PUBLISHED,
    )

    completed_donation = _get_or_create_donation(
        db,
        "FL-DEMO-1003",
        donor_id=donor_user.id,
        organization_id=donor_org.id,
        title="Seasonal Fresh Produce Crates",
        description="Tomatoes, carrots, leafy greens, and bananas sorted from morning stock.",
        category="Produce",
        quantity=Decimal("40.00"),
        remaining_quantity=Decimal("0.00"),
        unit="kg",
        dietary_type=DietaryType.VEGAN,
        allergens="None",
        storage_requirement=StorageRequirement.CHILLED,
        prepared_at=now - timedelta(hours=10),
        expires_at=now + timedelta(hours=36),
        pickup_window_start=now - timedelta(hours=9),
        pickup_window_end=now - timedelta(hours=6),
        pickup_address="14 Indiranagar 100ft Road",
        city="Bengaluru",
        status=DonationStatus.COMPLETED,
    )

    existing_req = db.execute(
        select(DonationRequest).where(DonationRequest.donation_id == completed_donation.id)
    ).scalar_one_or_none()
    if existing_req is None:
        req = DonationRequest(
            donation_id=completed_donation.id,
            ngo_org_id=ngo_org.id,
            requested_by_id=ngo_user.id,
            reviewed_by_id=donor_user.id,
            requested_quantity=Decimal("40.00"),
            notes="Needed for evening community kitchen meal prep.",
            review_notes="Approved — ready at rear loading dock.",
            status=DonationRequestStatus.COMPLETED,
        )
        db.add(req)
        db.flush()
        db.add(
            PickupAssignment(
                donation_id=completed_donation.id,
                request_id=req.id,
                volunteer_id=volunteer_user.id,
                assigned_by_id=admin_user.id,
                status=AssignmentStatus.DELIVERED,
                scheduled_pickup_at=now - timedelta(hours=8),
                actual_pickup_at=now - timedelta(hours=7, minutes=30),
                delivered_at=now - timedelta(hours=6, minutes=45),
                estimated_distance_km=Decimal("5.40"),
                notes="Delivered safely in insulated crates.",
            )
        )

    db.commit()


def main() -> None:
    db = SessionLocal()
    try:
        seed_demo_data(db)
        print("FoodLoop demo data seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
