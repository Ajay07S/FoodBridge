from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_roles
from app.core.rate_limit import enforce_auth_rate_limit
from app.database.session import get_db
from app.models.enums import RoleName
from app.models.identity import User
from app.schemas.auth import (
    AdminCreateUserRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Register a new donor, NGO, or volunteer account",
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return AuthService(db).register(payload, ip_address=_client_ip(request))


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Authenticate and issue JWT access + refresh tokens",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return AuthService(db).login(payload, ip_address=_client_ip(request))


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Rotate refresh token and issue a new token pair",
)
def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return AuthService(db).refresh(payload.refresh_token, ip_address=_client_ip(request))


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke refresh token(s) for the current user",
)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    AuthService(db).logout(
        current_user=current_user,
        refresh_token=payload.refresh_token,
        ip_address=_client_ip(request),
    )
    return MessageResponse(message="Logged out successfully")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Retrieve the currently authenticated user",
)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return AuthService(db).get_me(current_user)


@router.post(
    "/admin/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a user with any role (Admin only)",
)
def admin_create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    return AuthService(db).admin_create_user(
        payload,
        actor=admin,
        ip_address=_client_ip(request),
    )
