from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.enums import (
    OrganizationStatus,
    OrganizationType,
    RoleName,
    VehicleType,
    VerificationStatus,
)
from app.models.mixins import TimestampMixin, utc_now

if TYPE_CHECKING:
    from app.models.donations import DonationRequest, FoodDonation
    from app.models.platform import Notification


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[RoleName] = mapped_column(
        Enum(RoleName, name="role_name", native_enum=False, validate_strings=True),
        unique=True,
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    users: Mapped[list["User"]] = relationship(back_populates="role")


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        Index("ix_organizations_city_status", "city", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    organization_type: Mapped[OrganizationType] = mapped_column(
        Enum(OrganizationType, name="organization_type", native_enum=False, validate_strings=True),
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    address_line: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="India")
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    status: Mapped[OrganizationStatus] = mapped_column(
        Enum(
            OrganizationStatus,
            name="organization_status",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=OrganizationStatus.PENDING,
        index=True,
    )

    members: Mapped[list["User"]] = relationship(back_populates="organization")
    donor_profile: Mapped["DonorProfile | None"] = relationship(
        back_populates="organization",
        uselist=False,
        cascade="all, delete-orphan",
    )
    ngo_profile: Mapped["NGOProfile | None"] = relationship(
        back_populates="organization",
        uselist=False,
        cascade="all, delete-orphan",
    )
    verifications: Mapped[list["OrganizationVerification"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    donations: Mapped[list["FoodDonation"]] = relationship(back_populates="organization")
    donation_requests: Mapped[list["DonationRequest"]] = relationship(back_populates="ngo_organization")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_role_active", "role_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    role: Mapped["Role"] = relationship(back_populates="users")
    organization: Mapped["Organization | None"] = relationship(back_populates="members")
    volunteer_profile: Mapped["VolunteerProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    preference: Mapped["UserPreference | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_user_revoked", "user_id", "revoked_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class DonorProfile(TimestampMixin, Base):
    __tablename__ = "donor_profiles"
    __table_args__ = (
        CheckConstraint(
            "average_daily_surplus_kg IS NULL OR average_daily_surplus_kg >= 0",
            name="ck_donor_profiles_surplus_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    business_license_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cuisine_types: Mapped[str | None] = mapped_column(String(255), nullable=True)
    default_pickup_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    average_daily_surplus_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String(150), nullable=True)

    organization: Mapped["Organization"] = relationship(back_populates="donor_profile")


class NGOProfile(TimestampMixin, Base):
    __tablename__ = "ngo_profiles"
    __table_args__ = (
        CheckConstraint(
            "storage_capacity_kg >= 0",
            name="ck_ngo_profiles_storage_non_negative",
        ),
        CheckConstraint(
            "service_radius_km >= 0",
            name="ck_ngo_profiles_radius_non_negative",
        ),
        CheckConstraint(
            "fulfillment_score >= 0 AND fulfillment_score <= 100",
            name="ck_ngo_profiles_fulfillment_score_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    registration_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    storage_capacity_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    has_cold_storage: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_transport_vehicle: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accepted_food_categories: Mapped[str | None] = mapped_column(String(255), nullable=True)
    serving_capacity_meals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    service_radius_km: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        nullable=False,
        default=Decimal("10.00"),
    )
    operating_hours: Mapped[str | None] = mapped_column(String(160), nullable=True)
    fulfillment_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("50.00"),
    )

    organization: Mapped["Organization"] = relationship(back_populates="ngo_profile")


class VolunteerProfile(TimestampMixin, Base):
    __tablename__ = "volunteer_profiles"
    __table_args__ = (
        CheckConstraint(
            "max_load_kg >= 0",
            name="ck_volunteer_profiles_max_load_non_negative",
        ),
        CheckConstraint(
            "service_radius_km >= 0",
            name="ck_volunteer_profiles_radius_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    vehicle_type: Mapped[VehicleType] = mapped_column(
        Enum(VehicleType, name="vehicle_type", native_enum=False, validate_strings=True),
        nullable=False,
        default=VehicleType.NONE,
    )
    vehicle_plate: Mapped[str | None] = mapped_column(String(40), nullable=True)
    max_load_kg: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        nullable=False,
        default=Decimal("10.00"),
    )
    service_city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    service_radius_km: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        nullable=False,
        default=Decimal("10.00"),
    )
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    total_deliveries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    user: Mapped["User"] = relationship(back_populates="volunteer_profile")


class OrganizationVerification(TimestampMixin, Base):
    __tablename__ = "organization_verifications"
    __table_args__ = (
        Index("ix_org_verifications_org_status", "organization_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    submitted_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[VerificationStatus] = mapped_column(
        Enum(
            VerificationStatus,
            name="verification_status",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=VerificationStatus.PENDING,
        index=True,
    )
    document_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped["Organization"] = relationship(back_populates="verifications")
    submitted_by: Mapped["User"] = relationship(foreign_keys=[submitted_by_id])
    reviewed_by: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])


class UserPreference(TimestampMixin, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint(
            "preferred_radius_km > 0",
            name="ck_user_preferences_radius_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    push_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    expiry_alerts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pickup_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    preferred_radius_km: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        nullable=False,
        default=Decimal("15.00"),
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")

    user: Mapped["User"] = relationship(back_populates="preference")
