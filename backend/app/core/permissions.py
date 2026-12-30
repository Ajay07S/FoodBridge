from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.database.session import get_db
from app.models.enums import RoleName
from app.models.identity import User
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)

PRIVILEGED_ROLES = {RoleName.ADMIN, RoleName.OPERATIONS_MANAGER}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication credentials were not provided")

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("User account not found")
    if not user.is_active:
        raise ForbiddenError("User account is disabled")
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        return None
    return user


def require_roles(*allowed_roles: RoleName) -> Callable[..., User]:
    """Return a FastAPI dependency enforcing server-side role authorization."""

    allowed_set = set(allowed_roles)

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed_set:
            raise ForbiddenError("You do not have permission to perform this action")
        return current_user

    return _dependency


def ensure_org_access(user: User, organization_id: int) -> None:
    """Allow access only to members of the organization or privileged roles."""
    if user.role.name in PRIVILEGED_ROLES:
        return
    if user.organization_id != organization_id:
        raise ForbiddenError("You are not authorized to access this organization's records")
