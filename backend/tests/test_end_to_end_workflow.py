from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.models import RoleName, User


def _create_org_for(client: TestClient, headers: dict[str, str], name: str, org_type: str, city: str = "Bengaluru") -> int:
    resp = client.post(
        "/api/v1/organizations",
        json={
            "name": name,
            "organization_type": org_type,
            "address_line": "12 Demo Street",
            "city": city,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_complete_end_to_end_food_rescue_workflow(
    api_client: TestClient,
    phase2_db: Session,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    donor_user, donor_headers = seeded_users[RoleName.DONOR]
    ngo_user, ngo_headers = seeded_users[RoleName.NGO]
    vol_user, vol_headers = seeded_users[RoleName.VOLUNTEER]
    _, admin_headers = seeded_users[RoleName.ADMIN]

    _create_org_for(api_client, donor_headers, "Demo Bistro", "RESTAURANT")
    _create_org_for(api_client, ngo_headers, "Hope Kitchen", "NGO")

    now = datetime.now(timezone.utc)

    # 1-2. Donor creates and publishes a food donation
    donation_resp = api_client.post(
        "/api/v1/donations",
        json={
            "title": "Warm Dal & Rice Trays",
            "description": "Freshly prepared lunch surplus",
            "category": "Prepared Meals",
            "quantity": "20.00",
            "unit": "kg",
            "dietary_type": "VEGETARIAN",
            "storage_requirement": "HOT_HOLD",
            "prepared_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(hours=5)).isoformat(),
            "pickup_window_start": now.isoformat(),
            "pickup_window_end": (now + timedelta(hours=3)).isoformat(),
            "pickup_address": "12 Demo Street",
            "city": "Bengaluru",
            "publish": True,
        },
        headers=donor_headers,
    )
    assert donation_resp.status_code == 201, donation_resp.text
    donation_id = donation_resp.json()["id"]
    assert donation_resp.json()["status"] == "PUBLISHED"

    # Volunteer / NGO cannot create donations
    assert api_client.post(
        "/api/v1/donations",
        json={
            "title": "Unauthorized Donation",
            "category": "Bakery",
            "quantity": "5",
            "prepared_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(hours=5)).isoformat(),
            "pickup_window_start": now.isoformat(),
            "pickup_window_end": (now + timedelta(hours=3)).isoformat(),
            "pickup_address": "12 Demo Street",
            "city": "Bengaluru",
        },
        headers=ngo_headers,
    ).status_code == 403

    # 3-4. NGO discovers donation via search & filter
    browse = api_client.get(
        "/api/v1/donations",
        params={"only_available": True, "category": "Prepared Meals", "search": "Dal"},
        headers=ngo_headers,
    )
    assert browse.status_code == 200
    assert any(d["id"] == donation_id for d in browse.json())

    # Over-request quantity rejected
    too_much = api_client.post(
        "/api/v1/requests",
        json={"donation_id": donation_id, "requested_quantity": "50.00"},
        headers=ngo_headers,
    )
    assert too_much.status_code == 400

    # 5. NGO requests donation
    req_resp = api_client.post(
        "/api/v1/requests",
        json={
            "donation_id": donation_id,
            "requested_quantity": "20.00",
            "notes": "For evening community dinner",
        },
        headers=ngo_headers,
    )
    assert req_resp.status_code == 201, req_resp.text
    request_id = req_resp.json()["id"]
    assert req_resp.json()["status"] == "PENDING"

    # Duplicate active request rejected
    dup_req = api_client.post(
        "/api/v1/requests",
        json={"donation_id": donation_id, "requested_quantity": "5.00"},
        headers=ngo_headers,
    )
    assert dup_req.status_code == 409

    # NGO cannot approve its own request
    assert api_client.patch(
        f"/api/v1/requests/{request_id}/approve",
        headers=ngo_headers,
    ).status_code == 403

    # 6. Donor approves request -> auto-creates OPEN pickup assignment
    approve_resp = api_client.patch(
        f"/api/v1/requests/{request_id}/approve",
        json={"review_notes": "Ready at kitchen loading bay"},
        headers=donor_headers,
    )
    assert approve_resp.status_code == 200, approve_resp.text
    assert approve_resp.json()["status"] == "APPROVED"
    assignment_id = approve_resp.json()["assignment_id"]
    assert assignment_id is not None

    # NGO cannot confirm receipt before delivery
    assert api_client.patch(
        f"/api/v1/requests/{request_id}/confirm-receipt",
        headers=ngo_headers,
    ).status_code == 400

    # 7. Donor lists active volunteers & assigns volunteer
    vol_list = api_client.get("/api/v1/admin/volunteers", headers=donor_headers)
    assert vol_list.status_code == 200
    assert any(v["id"] == vol_user.id for v in vol_list.json())

    assign_resp = api_client.post(
        f"/api/v1/assignments/{assignment_id}/assign",
        json={"volunteer_id": vol_user.id, "notes": "Pick up before 8 PM"},
        headers=donor_headers,
    )
    assert assign_resp.status_code == 200, assign_resp.text
    assert assign_resp.json()["status"] == "ASSIGNED"

    # Donor cannot confirm pickup on volunteer's behalf
    assert api_client.patch(
        f"/api/v1/assignments/{assignment_id}/pickup",
        headers=donor_headers,
    ).status_code == 403

    # Volunteer cannot confirm delivery before pickup
    assert api_client.patch(
        f"/api/v1/assignments/{assignment_id}/deliver",
        headers=vol_headers,
    ).status_code == 400

    # 8. Volunteer confirms pickup
    pickup_resp = api_client.patch(
        f"/api/v1/assignments/{assignment_id}/pickup",
        json={"notes": "Loaded insulated boxes"},
        headers=vol_headers,
    )
    assert pickup_resp.status_code == 200, pickup_resp.text
    assert pickup_resp.json()["status"] == "PICKED_UP"

    # 9. Volunteer confirms delivery
    deliver_resp = api_client.patch(
        f"/api/v1/assignments/{assignment_id}/deliver",
        json={"notes": "Handed over to NGO coordinator"},
        headers=vol_headers,
    )
    assert deliver_resp.status_code == 200, deliver_resp.text
    assert deliver_resp.json()["status"] == "DELIVERED"

    # Donor cannot confirm receipt on NGO's behalf
    assert api_client.patch(
        f"/api/v1/requests/{request_id}/confirm-receipt",
        headers=donor_headers,
    ).status_code == 403

    # 10. NGO confirms receipt -> donation COMPLETED
    receipt_resp = api_client.patch(
        f"/api/v1/requests/{request_id}/confirm-receipt",
        json={"review_notes": "All trays received in good condition"},
        headers=ngo_headers,
    )
    assert receipt_resp.status_code == 200, receipt_resp.text
    assert receipt_resp.json()["status"] == "COMPLETED"
    assert receipt_resp.json()["donation_status"] == "COMPLETED"

    # Verify live DB dashboard metrics across all roles
    donor_dash = api_client.get("/api/v1/dashboard/summary", headers=donor_headers).json()
    assert donor_dash["metrics"]["completed_donations"] == 1
    assert donor_dash["metrics"]["total_quantity_donated"] == 20.0

    ngo_dash = api_client.get("/api/v1/dashboard/summary", headers=ngo_headers).json()
    assert ngo_dash["metrics"]["completed_requests"] == 1
    assert ngo_dash["metrics"]["received_quantity"] == 20.0

    vol_dash = api_client.get("/api/v1/dashboard/summary", headers=vol_headers).json()
    assert vol_dash["metrics"]["completed_deliveries"] == 1

    admin_dash = api_client.get("/api/v1/dashboard/summary", headers=admin_headers).json()
    assert admin_dash["metrics"]["completed_donations"] == 1
    assert admin_dash["metrics"]["total_quantity_redistributed"] == 20.0

    # Notifications exist for workflow participants
    ngo_notifs = api_client.get("/api/v1/notifications", headers=ngo_headers)
    assert ngo_notifs.status_code == 200
    assert len(ngo_notifs.json()) >= 2
    first_notif_id = ngo_notifs.json()[0]["id"]
    mark_read = api_client.patch(f"/api/v1/notifications/{first_notif_id}/read", headers=ngo_headers)
    assert mark_read.status_code == 200
    assert mark_read.json()["is_read"] is True


def test_request_rejection_reopens_donation_and_volunteer_self_accept(
    api_client: TestClient,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    _, donor_headers = seeded_users[RoleName.DONOR]
    _, ngo_headers = seeded_users[RoleName.NGO]
    _, vol_headers = seeded_users[RoleName.VOLUNTEER]

    _create_org_for(api_client, donor_headers, "Bakery Donor", "BAKERY")
    _create_org_for(api_client, ngo_headers, "Charity NGO", "NGO")

    now = datetime.now(timezone.utc)
    d = api_client.post(
        "/api/v1/donations",
        json={
            "title": "Bread Loaves",
            "category": "Bakery",
            "quantity": "10",
            "unit": "kg",
            "prepared_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(hours=6)).isoformat(),
            "pickup_window_start": now.isoformat(),
            "pickup_window_end": (now + timedelta(hours=4)).isoformat(),
            "pickup_address": "12 Demo Street",
            "city": "Bengaluru",
            "publish": True,
        },
        headers=donor_headers,
    ).json()

    r1 = api_client.post(
        "/api/v1/requests",
        json={"donation_id": d["id"], "requested_quantity": "10"},
        headers=ngo_headers,
    ).json()
    rej = api_client.patch(
        f"/api/v1/requests/{r1['id']}/reject",
        json={"review_notes": "Timing mismatch"},
        headers=donor_headers,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    # Donation returned to PUBLISHED
    refreshed = api_client.get(f"/api/v1/donations/{d['id']}", headers=ngo_headers).json()
    assert refreshed["status"] == "PUBLISHED"

    # Re-request -> approve -> volunteer self-accepts from /assignments/available
    r2 = api_client.post(
        "/api/v1/requests",
        json={"donation_id": d["id"], "requested_quantity": "10"},
        headers=ngo_headers,
    ).json()
    app_r2 = api_client.patch(
        f"/api/v1/requests/{r2['id']}/approve",
        headers=donor_headers,
    ).json()
    available = api_client.get("/api/v1/assignments/available", headers=vol_headers).json()
    assert any(a["id"] == app_r2["assignment_id"] for a in available)

    accepted = api_client.post(
        f"/api/v1/assignments/{app_r2['assignment_id']}/accept",
        headers=vol_headers,
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"


def test_admin_endpoints_enforce_rbac_and_list_records(
    api_client: TestClient,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    _, donor_headers = seeded_users[RoleName.DONOR]
    _, admin_headers = seeded_users[RoleName.ADMIN]
    _, ngo_headers = seeded_users[RoleName.NGO]
    ngo_user, _ = seeded_users[RoleName.NGO]

    assert api_client.get("/api/v1/admin/users", headers=donor_headers).status_code == 403
    assert api_client.get("/api/v1/admin/verifications", headers=ngo_headers).status_code == 403
    assert api_client.get("/api/v1/admin/activity-logs", headers=donor_headers).status_code == 403

    users = api_client.get("/api/v1/admin/users", headers=admin_headers)
    assert users.status_code == 200
    assert len(users.json()) >= 4

    # Disable then re-enable NGO account
    disabled = api_client.patch(
        f"/api/v1/admin/users/{ngo_user.id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    enabled = api_client.patch(
        f"/api/v1/admin/users/{ngo_user.id}/status",
        json={"is_active": True},
        headers=admin_headers,
    )
    assert enabled.status_code == 200
    assert enabled.json()["is_active"] is True

    # Ensure get_current_user dependency is unaffected (sanity)
    assert get_current_user is not None
