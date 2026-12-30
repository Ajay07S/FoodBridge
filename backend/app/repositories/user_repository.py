from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import RoleName
from app.models.identity import Role, User, UserPreference


class RoleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_name(self, name: RoleName) -> Role | None:
        return self.db.execute(select(Role).where(Role.name == name)).scalar_one_or_none()

    def get_or_create(self, name: RoleName, description: str | None = None) -> Role:
        role = self.get_by_name(name)
        if role is not None:
            return role
        role = Role(name=name, description=description or f"{name.value} platform role")
        self.db.add(role)
        self.db.flush()
        return role


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.execute(
            select(User)
            .options(joinedload(User.role), joinedload(User.organization))
            .where(User.id == user_id)
        ).scalar_one_or_none()

    def get_by_email(self, email: str) -> User | None:
        return self.db.execute(
            select(User)
            .options(joinedload(User.role), joinedload(User.organization))
            .where(User.email == email.lower())
        ).scalar_one_or_none()

    def create(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        role_id: int,
        phone: str | None = None,
        organization_id: int | None = None,
        is_verified: bool = False,
    ) -> User:
        user = User(
            email=email.lower(),
            password_hash=password_hash,
            full_name=full_name,
            phone=phone,
            role_id=role_id,
            organization_id=organization_id,
            is_active=True,
            is_verified=is_verified,
        )
        self.db.add(user)
        self.db.flush()
        self.db.add(UserPreference(user_id=user.id))
        self.db.flush()
        return user
