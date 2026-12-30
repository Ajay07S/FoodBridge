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
from app.models.enums import AssignmentStatus
from app.models.mixins import TimestampMixin, utc_now

if TYPE_CHECKING:
    from app.models.donations import DonationRequest, FoodDonation
    from app.models.identity import User


class PickupAssignment(TimestampMixin, Base):
    __tablename__ = "pickup_assignments"
    __table_args__ = (
        CheckConstraint(
            "estimated_distance_km IS NULL OR estimated_distance_km >= 0",
            name="ck_pickup_assignments_distance_non_negative",
        ),
        Index("ix_pickup_assignments_volunteer_status", "volunteer_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donation_id: Mapped[int] = mapped_column(
        ForeignKey("food_donations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[int | None] = mapped_column(
        ForeignKey("donation_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    volunteer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        Enum(AssignmentStatus, name="assignment_status", native_enum=False, validate_strings=True),
        nullable=False,
        default=AssignmentStatus.OPEN,
        index=True,
    )
    scheduled_pickup_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    actual_pickup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_distance_km: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    donation: Mapped["FoodDonation"] = relationship(back_populates="pickup_assignments")
    request: Mapped["DonationRequest | None"] = relationship(foreign_keys=[request_id])
    volunteer: Mapped["User | None"] = relationship(foreign_keys=[volunteer_id])
    assigned_by: Mapped["User | None"] = relationship(foreign_keys=[assigned_by_id])
    verification: Mapped["PickupVerification | None"] = relationship(
        back_populates="assignment",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PickupVerification(Base):
    __tablename__ = "pickup_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("pickup_assignments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    donation_id: Mapped[int] = mapped_column(
        ForeignKey("food_donations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    qr_token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    handover_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    assignment: Mapped["PickupAssignment"] = relationship(back_populates="verification")
    donation: Mapped["FoodDonation"] = relationship(foreign_keys=[donation_id])
    verified_by: Mapped["User | None"] = relationship(foreign_keys=[verified_by_id])
