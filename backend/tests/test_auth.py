from datetime import timedelta

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config as config_module
from app.core.rate_limit import auth_rate_limiter
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import RoleName, User, VolunteerProfile


def test_argon2_password_hashing_and_verification() -> None:
    raw = "StrongPass99!"
    hashed1 = hash_password(raw)
    hashed2 = hash_password(raw)
    assert hashed1 != raw
    assert hashed1.startswith("$argon2")
    assert hashed1 != hashed2  # salted uniquely
    assert verify_password(raw, hashed1) is True
    assert verify_password("WrongPass99!", hashed1) is False
    assert verify_password(raw, "not-a-valid-hash") is False


def test_jwt_access_token_decode_and_expiration() -> None:
    token, _ = create_access_token(subject=42, role="DONOR", organization_id=7)
    decoded = decode_token(token, expected_type="access")
    assert decoded["sub"] == "42"
    assert decoded["role"] == "DONOR"
    assert decoded["org_id"] == 7

    with pytest.raises(jwt.InvalidTokenError):
        decode_token(token, expected_type="refresh")

    expired_token, _ = create_access_token(
        subject=42,
        role="DONOR",
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(expired_token, expected_type="access")

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            token,
            "wrong-secret-key-that-is-at-least-32-bytes!",
            algorithms=[config_module.settings.JWT_ALGORITHM],
        )


def test_register_login_refresh_logout_flow(
    api_client: TestClient,
    phase2_db: Session,
) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "volunteer1@example.com",
            "password": "Password123",
            "full_name": "Asha Volunteer",
            "role": "VOLUNTEER",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert "password_hash" not in str(data)
    assert data["user"]["role"] == "VOLUNTEER"
    assert data["token_type"] == "bearer"

    access_token = data["access_token"]
    refresh_token = data["refresh_token"]

    # Volunteer profile auto-created
    vol_user = phase2_db.execute(
        select(User).where(User.email == "volunteer1@example.com")
    ).scalar_one()
    assert phase2_db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == vol_user.id)
    ).scalar_one_or_none() is not None

    # Authenticated /me succeeds
    me = api_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "volunteer1@example.com"

    # Refresh token cannot be used as access token
    bad_me = api_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh_token}"})
    assert bad_me.status_code == 401

    # Rotate refresh token
    refreshed = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh_token

    # Old refresh token is revoked and rejected on replay
    replay = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert replay.status_code == 401

    # Logout revokes new refresh token
    logout = api_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert logout.status_code == 200

    after_logout = api_client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401


def test_registration_blocks_privilege_escalation_and_duplicates(api_client: TestClient) -> None:
    for privileged_role in ("ADMIN", "OPERATIONS_MANAGER"):
        resp = api_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"evil-{privileged_role.lower()}@example.com",
                "password": "Password123",
                "full_name": "Attempt Escalation",
                "role": privileged_role,
            },
        )
        assert resp.status_code == 403

    first = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "donor@example.com",
            "password": "Password123",
            "full_name": "Donor One",
            "role": "DONOR",
        },
    )
    assert first.status_code == 201

    duplicate = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "DONOR@example.com",
            "password": "Password123",
            "full_name": "Donor Dup",
            "role": "DONOR",
        },
    )
    assert duplicate.status_code == 409


def test_invalid_credentials_and_disabled_user_login(
    api_client: TestClient,
    phase2_db: Session,
) -> None:
    api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "password": "Password123",
            "full_name": "Regular User",
            "role": "DONOR",
        },
    )
    wrong_pw = api_client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401

    unknown = api_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert unknown.status_code == 401

    user = phase2_db.execute(select(User).where(User.email == "user@example.com")).scalar_one()
    user.is_active = False
    phase2_db.commit()

    disabled = api_client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "Password123"},
    )
    assert disabled.status_code == 403


def test_admin_create_user_enforces_rbac(
    api_client: TestClient,
    seeded_users: dict[RoleName, tuple[User, dict[str, str]]],
) -> None:
    _, donor_headers = seeded_users[RoleName.DONOR]
    _, admin_headers = seeded_users[RoleName.ADMIN]

    forbidden = api_client.post(
        "/api/v1/auth/admin/users",
        json={
            "email": "ops-new@example.com",
            "password": "Password123",
            "full_name": "Ops Manager",
            "role": "OPERATIONS_MANAGER",
        },
        headers=donor_headers,
    )
    assert forbidden.status_code == 403

    created = api_client.post(
        "/api/v1/auth/admin/users",
        json={
            "email": "ops-new@example.com",
            "password": "Password123",
            "full_name": "Ops Manager",
            "role": "OPERATIONS_MANAGER",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201
    assert created.json()["role"] == "OPERATIONS_MANAGER"
    assert created.json()["is_verified"] is True


def test_auth_rate_limiting_returns_429(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    auth_rate_limiter.reset()
    monkeypatch.setattr(config_module.settings, "AUTH_RATE_LIMIT_REQUESTS", 3)
    monkeypatch.setattr(config_module.settings, "AUTH_RATE_LIMIT_WINDOW_SECONDS", 60)

    for _ in range(3):
        resp = api_client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Password123"},
        )
        assert resp.status_code == 401

    limited = api_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert limited.status_code == 429
    assert "retry-after" in limited.headers
