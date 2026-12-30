from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActivityLog, Notification, RoleName, User


def test_organization_creation_profiles_and_access_isolation(
    api_client: TestClient,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    _, donor_headers = seeded_users[RoleName.DONOR]
    _, ngo_headers = seeded_users[RoleName.NGO]
    _, vol_headers = seeded_users[RoleName.VOLUNTEER]
    _, ops_headers = seeded_users[RoleName.OPERATIONS_MANAGER]

    # Donor creates organization (PENDING)
    donor_org_resp = api_client.post(
        "/api/v1/organizations",
        json={
            "name": "Spice Hub Restaurant",
            "organization_type": "RESTAURANT",
            "address_line": "14 Indiranagar 100ft Rd",
            "city": "Bengaluru",
            "latitude": "12.971599",
            "longitude": "77.594566",
        },
        headers=donor_headers,
    )
    assert donor_org_resp.status_code == 201
    donor_org_id = donor_org_resp.json()["id"]
    assert donor_org_resp.json()["status"] == "PENDING"

    # Donor cannot create a second org
    dup_org = api_client.post(
        "/api/v1/organizations",
        json={
            "name": "Second Restaurant",
            "organization_type": "RESTAURANT",
            "address_line": "99 Main St",
            "city": "Bengaluru",
        },
        headers=donor_headers,
    )
    assert dup_org.status_code == 409

    # Donor sets donor profile
    donor_profile = api_client.put(
        f"/api/v1/organizations/{donor_org_id}/donor-profile",
        json={
            "business_license_number": "FSSAI-123456",
            "cuisine_types": "North Indian, Chinese",
            "average_daily_surplus_kg": "22.50",
        },
        headers=donor_headers,
    )
    assert donor_profile.status_code == 200
    assert donor_profile.json()["business_license_number"] == "FSSAI-123456"

    # NGO cannot view/modify donor's PENDING organization
    assert api_client.get(f"/api/v1/organizations/{donor_org_id}", headers=ngo_headers).status_code == 403
    assert api_client.put(
        f"/api/v1/organizations/{donor_org_id}",
        json={"name": "Hijacked Name"},
        headers=ngo_headers,
    ).status_code == 403

    # Operations manager CAN view pending org
    assert api_client.get(f"/api/v1/organizations/{donor_org_id}", headers=ops_headers).status_code == 200

    # Volunteer profile RBAC
    assert api_client.put(
        "/api/v1/organizations/me/volunteer-profile",
        json={"vehicle_type": "MOTORBIKE", "max_load_kg": "15.00"},
        headers=donor_headers,
    ).status_code == 403

    vol_profile = api_client.put(
        "/api/v1/organizations/me/volunteer-profile",
        json={
            "vehicle_type": "MOTORBIKE",
            "vehicle_plate": "KA-01-AB-1234",
            "max_load_kg": "15.00",
            "service_city": "Bengaluru",
        },
        headers=vol_headers,
    )
    assert vol_profile.status_code == 200
    assert vol_profile.json()["vehicle_type"] == "MOTORBIKE"


def test_organization_verification_and_status_workflow(
    api_client: TestClient,
    phase2_db: Session,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    ngo_user, ngo_headers = seeded_users[RoleName.NGO]
    _, ops_headers = seeded_users[RoleName.OPERATIONS_MANAGER]
    _, admin_headers = seeded_users[RoleName.ADMIN]

    org_resp = api_client.post(
        "/api/v1/organizations",
        json={
            "name": "Hope Shelter Foundation",
            "organization_type": "NGO",
            "address_line": "88 Park Street",
            "city": "Chennai",
        },
        headers=ngo_headers,
    )
    assert org_resp.status_code == 201
    org_id = org_resp.json()["id"]

    # Upsert NGO profile
    ngo_prof = api_client.put(
        f"/api/v1/organizations/{org_id}/ngo-profile",
        json={
            "registration_number": "NGO-TN-2025-09",
            "storage_capacity_kg": "400.00",
            "has_cold_storage": True,
            "has_transport_vehicle": True,
            "serving_capacity_meals": 300,
        },
        headers=ngo_headers,
    )
    assert ngo_prof.status_code == 200

    # Pending org hidden from unauthenticated public list
    public_before = api_client.get("/api/v1/organizations")
    assert public_before.status_code == 200
    assert all(item["id"] != org_id for item in public_before.json())

    # Submit verification request
    verif = api_client.post(
        f"/api/v1/organizations/{org_id}/verifications",
        json={"document_reference": "doc://reg-cert-09.pdf", "submission_notes": "Valid trust deed"},
        headers=ngo_headers,
    )
    assert verif.status_code == 201
    verif_id = verif.json()["id"]
    assert verif.json()["status"] == "PENDING"

    # Duplicate pending verification blocked
    dup_verif = api_client.post(
        f"/api/v1/organizations/{org_id}/verifications",
        json={"document_reference": "doc://dup.pdf"},
        headers=ngo_headers,
    )
    assert dup_verif.status_code == 409

    # NGO cannot self-approve
    self_approve = api_client.patch(
        f"/api/v1/organizations/verifications/{verif_id}/review",
        json={"status": "APPROVED"},
        headers=ngo_headers,
    )
    assert self_approve.status_code == 403

    # Operations manager approves verification
    approved = api_client.patch(
        f"/api/v1/organizations/verifications/{verif_id}/review",
        json={"status": "APPROVED", "review_notes": "All documents checked"},
        headers=ops_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    # Re-reviewing already-decided verification fails
    re_review = api_client.patch(
        f"/api/v1/organizations/verifications/{verif_id}/review",
        json={"status": "REJECTED"},
        headers=admin_headers,
    )
    assert re_review.status_code == 400

    # Organization is now VERIFIED and visible publicly
    public_after = api_client.get("/api/v1/organizations")
    assert public_after.status_code == 200
    assert any(item["id"] == org_id and item["status"] == "VERIFIED" for item in public_after.json())

    # Notification + ActivityLog recorded
    notifs = phase2_db.execute(
        select(Notification).where(Notification.user_id == ngo_user.id)
    ).scalars().all()
    assert len(notifs) == 1
    assert notifs[0].notification_type == "ORG_VERIFIED"

    logs = phase2_db.execute(
        select(ActivityLog).where(ActivityLog.action == "ORGANIZATION_VERIFICATION_REVIEWED")
    ).scalars().all()
    assert len(logs) == 1

    # Admin suspends org status
    suspended = api_client.patch(
        f"/api/v1/organizations/{org_id}/status",
        json={"status": "SUSPENDED", "reason": "Temporary audit hold"},
        headers=admin_headers,
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "SUSPENDED"
