from datetime import datetime, timezone

import jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.enums import RoleName
from app.models.identity import User, VolunteerProfile
from app.models.mixins import utc_now
from app.repositories.platform_repository import PlatformRepository
from app.repositories.token_repository import RefreshTokenRepository
from app.repositories.user_repository import RoleRepository, UserRepository
from app.schemas.auth import (
    AdminCreateUserRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

SELF_REGISTER_ALLOWED_ROLES = {RoleName.DONOR, RoleName.NGO, RoleName.VOLUNTEER}


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role.name,
        organization_id=user.organization_id,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.roles = RoleRepository(db)
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.platform = PlatformRepository(db)

    def _issue_token_pair(self, user: User) -> TokenResponse:
        access_token, _ = create_access_token(
            subject=user.id,
            role=user.role.name.value,
            organization_id=user.organization_id,
        )
        refresh_token, jti, refresh_expires = create_refresh_token(
            subject=user.id,
            role=user.role.name.value,
        )
        self.tokens.create(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_expires,
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=_to_user_response(user),
        )

    def register(self, payload: RegisterRequest, *, ip_address: str | None = None) -> TokenResponse:
        if payload.role not in SELF_REGISTER_ALLOWED_ROLES:
            raise ForbiddenError(
                "Self-registration is only permitted for DONOR, NGO, and VOLUNTEER roles"
            )
        return self._create_user_and_tokens(
            payload=payload,
            actor_user_id=None,
            is_verified=False,
            ip_address=ip_address,
        )

    def admin_create_user(
        self,
        payload: AdminCreateUserRequest,
        *,
        actor: User,
        ip_address: str | None = None,
    ) -> UserResponse:
        if self.users.get_by_email(payload.email) is not None:
            raise ConflictError("An account with this email already exists")

        role = self.roles.get_or_create(payload.role)
        user = self.users.create(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            phone=payload.phone,
            role_id=role.id,
            is_verified=payload.role in {RoleName.ADMIN, RoleName.OPERATIONS_MANAGER},
        )
        if payload.role == RoleName.VOLUNTEER:
            self.db.add(VolunteerProfile(user_id=user.id))
            self.db.flush()

        self.platform.log_activity(
            action="USER_CREATED_BY_ADMIN",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=actor.id,
            details={"email": user.email, "role": payload.role.value},
            ip_address=ip_address,
        )
        self.db.commit()
        refreshed = self.users.get_by_id(user.id)
        assert refreshed is not None
        return _to_user_response(refreshed)

    def _create_user_and_tokens(
        self,
        *,
        payload: RegisterRequest,
        actor_user_id: int | None,
        is_verified: bool,
        ip_address: str | None,
    ) -> TokenResponse:
        if self.users.get_by_email(payload.email) is not None:
            raise ConflictError("An account with this email already exists")

        role = self.roles.get_or_create(payload.role)
        user = self.users.create(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            phone=payload.phone,
            role_id=role.id,
            is_verified=is_verified,
        )
        if payload.role == RoleName.VOLUNTEER:
            self.db.add(VolunteerProfile(user_id=user.id))
            self.db.flush()

        user.last_login_at = utc_now()
        user_loaded = self.users.get_by_id(user.id)
        assert user_loaded is not None
        token_response = self._issue_token_pair(user_loaded)

        self.platform.log_activity(
            action="USER_REGISTERED",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=actor_user_id or user.id,
            details={"role": payload.role.value},
            ip_address=ip_address,
        )
        self.db.commit()
        return token_response

    def login(self, payload: LoginRequest, *, ip_address: str | None = None) -> TokenResponse:
        user = self.users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise ForbiddenError("User account is disabled")

        user.last_login_at = utc_now()
        token_response = self._issue_token_pair(user)
        self.platform.log_activity(
            action="USER_LOGIN",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            organization_id=user.organization_id,
            ip_address=ip_address,
        )
        self.db.commit()
        return token_response

    def refresh(self, refresh_token: str, *, ip_address: str | None = None) -> TokenResponse:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            jti = str(payload["jti"])
            user_id = int(payload["sub"])
        except (jwt.PyJWTError, KeyError, ValueError) as exc:
            raise UnauthorizedError("Invalid or expired refresh token") from exc

        record = self.tokens.get_by_jti(jti)
        if record is None or record.user_id != user_id:
            raise UnauthorizedError("Refresh token not recognized")
        if record.revoked_at is not None:
            raise UnauthorizedError("Refresh token has been revoked")

        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= utc_now():
            raise UnauthorizedError("Refresh token has expired")

        if record.token_hash != hash_token(refresh_token):
            raise UnauthorizedError("Refresh token signature mismatch")

        user = self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User account is unavailable")

        # Rotate refresh token
        self.tokens.revoke(record)
        new_tokens = self._issue_token_pair(user)
        self.platform.log_activity(
            action="TOKEN_REFRESHED",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            ip_address=ip_address,
        )
        self.db.commit()
        return new_tokens

    def logout(
        self,
        *,
        current_user: User,
        refresh_token: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        if refresh_token:
            try:
                payload = decode_token(refresh_token, expected_type="refresh")
                jti = str(payload["jti"])
                record = self.tokens.get_by_jti(jti)
                if record is not None and record.user_id == current_user.id and record.revoked_at is None:
                    self.tokens.revoke(record)
            except (jwt.PyJWTError, KeyError, ValueError):
                # Still succeed idempotently without leaking token details
                pass
        else:
            self.tokens.revoke_all_for_user(current_user.id)

        self.platform.log_activity(
            action="USER_LOGOUT",
            entity_type="user",
            entity_id=current_user.id,
            actor_user_id=current_user.id,
            ip_address=ip_address,
        )
        self.db.commit()

    def get_me(self, current_user: User) -> UserResponse:
        return _to_user_response(current_user)
