from sqlalchemy.orm import Session

from app.models.enums import RoleName
from app.repositories.user_repository import RoleRepository

DEFAULT_ROLE_DESCRIPTIONS: dict[RoleName, str] = {
    RoleName.ADMIN: "Platform administrator with full governance access",
    RoleName.DONOR: "Food donor organization or representative",
    RoleName.NGO: "NGO or food bank receiving surplus food",
    RoleName.VOLUNTEER: "Delivery partner or volunteer handling pickups",
    RoleName.OPERATIONS_MANAGER: "Operations manager overseeing verification and logistics",
}


def seed_roles(db: Session) -> None:
    """Idempotently ensure the five canonical RBAC roles exist."""
    repo = RoleRepository(db)
    for role_name, description in DEFAULT_ROLE_DESCRIPTIONS.items():
        repo.get_or_create(role_name, description=description)
    db.commit()
