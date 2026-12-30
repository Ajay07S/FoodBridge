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
    DietaryType,
    DonationRequestStatus,
    DonationStatus,
    SafetyRiskLevel,
    StorageRequirement,
)
from app.models.mixins import TimestampMixin, utc_now

if TYPE_CHECKING:
    from app.models.identity import Organization, User
    from app.models.logistics import PickupAssignment


class FoodDonation(TimestampMixin, Base):
    __tablename__ = "food_donations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_food_donations_quantity_positive"),
        CheckConstraint(
            "remaining_quantity >= 0",
            name="ck_food_donations_remaining_non_negative",
        ),
        CheckConstraint(
            "remaining_quantity <= quantity",
            name="ck_food_donations_remaining_lte_quantity",
        ),
        Index("ix_food_donations_status_expires", "status", "expires_at"),
        Index("ix_food_donations_city_category", "city", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    batch_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="kg")
    dietary_type: Mapped[DietaryType] = mapped_column(
        Enum(DietaryType, name="dietary_type", native_enum=False, validate_strings=True),
        nullable=False,
        default=DietaryType.VEGETARIAN,
    )
    allergens: Mapped[str | None] = mapped_column(String(255), nullable=True)
    storage_requirement: Mapped[StorageRequirement] = mapped_column(
        Enum(
            StorageRequirement,
            name="storage_requirement",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=StorageRequirement.AMBIENT,
    )
    prepared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    pickup_window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    status: Mapped[DonationStatus] = mapped_column(
        Enum(DonationStatus, name="donation_status", native_enum=False, validate_strings=True),
        nullable=False,
        default=DonationStatus.DRAFT,
        index=True,
    )

    donor: Mapped["User"] = relationship(foreign_keys=[donor_id])
    organization: Mapped["Organization"] = relationship(back_populates="donations")
    images: Mapped[list["DonationImage"]] = relationship(
        back_populates="donation",
        cascade="all, delete-orphan",
    )
    requests: Mapped[list["DonationRequest"]] = relationship(
        back_populates="donation",
        cascade="all, delete-orphan",
    )
    safety_records: Mapped[list["FoodSafetyRecord"]] = relationship(
        back_populates="donation",
        cascade="all, delete-orphan",
    )
    pickup_assignments: Mapped[list["PickupAssignment"]] = relationship(
        back_populates="donation",
        cascade="all, delete-orphan",
    )


class DonationImage(Base):
    __tablename__ = "donation_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donation_id: Mapped[int] = mapped_column(
        ForeignKey("food_donations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    donation: Mapped["FoodDonation"] = relationship(back_populates="images")
    uploaded_by: Mapped["User | None"] = relationship(foreign_keys=[uploaded_by_id])


class DonationRequest(TimestampMixin, Base):
    __tablename__ = "donation_requests"
    __table_args__ = (
        CheckConstraint(
            "requested_quantity > 0",
            name="ck_donation_requests_quantity_positive",
        ),
        Index("ix_donation_requests_donation_status", "donation_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donation_id: Mapped[int] = mapped_column(
        ForeignKey("food_donations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ngo_org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    requested_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[DonationRequestStatus] = mapped_column(
        Enum(
            DonationRequestStatus,
            name="donation_request_status",
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=DonationRequestStatus.PENDING,
        index=True,
    )

    donation: Mapped["FoodDonation"] = relationship(back_populates="requests")
    ngo_organization: Mapped["Organization"] = relationship(back_populates="donation_requests")
    requested_by: Mapped["User"] = relationship(foreign_keys=[requested_by_id])
    reviewed_by: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])


class FoodSafetyRecord(Base):
    __tablename__ = "food_safety_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donation_id: Mapped[int] = mapped_column(
        ForeignKey("food_donations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    verified_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    temperature_celsius: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    storage_compliant: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    packaging_intact: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allergen_labeled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    human_verification_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    risk_level: Mapped[SafetyRiskLevel] = mapped_column(
        Enum(SafetyRiskLevel, name="safety_risk_level", native_enum=False, validate_strings=True),
        nullable=False,
        default=SafetyRiskLevel.MEDIUM,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    donation: Mapped["FoodDonation"] = relationship(back_populates="safety_records")
    verified_by: Mapped["User | None"] = relationship(foreign_keys=[verified_by_id])
