from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.donations import DonationRequest, FoodDonation
from app.models.enums import (
    AssignmentStatus,
    DietaryType,
    DonationRequestStatus,
    DonationStatus,
    RoleName,
)
from app.models.identity import Organization, Role, User
from app.models.logistics import PickupAssignment
from app.models.mixins import utc_now
from app.models.platform import ActivityLog, Notification


class DonationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, donation_id: int) -> FoodDonation | None:
        return self.db.execute(
            select(FoodDonation)
            .options(
                joinedload(FoodDonation.organization),
                joinedload(FoodDonation.donor),
                joinedload(FoodDonation.requests),
            )
            .where(FoodDonation.id == donation_id)
        ).unique().scalar_one_or_none()

    def create(self, **fields) -> FoodDonation:
        donation = FoodDonation(**fields)
        self.db.add(donation)
        self.db.flush()
        return donation

    def list_donations(
        self,
        *,
        status: DonationStatus | None = None,
        category: str | None = None,
        city: str | None = None,
        dietary_type: DietaryType | None = None,
        search: str | None = None,
        organization_id: int | None = None,
        only_available: bool = False,
        include_drafts: bool = False,
    ) -> list[FoodDonation]:
        stmt = select(FoodDonation).options(
            joinedload(FoodDonation.organization),
            joinedload(FoodDonation.donor),
            joinedload(FoodDonation.requests),
        )
        if organization_id is not None:
            stmt = stmt.where(FoodDonation.organization_id == organization_id)
        elif not include_drafts:
            stmt = stmt.where(FoodDonation.status != DonationStatus.DRAFT)

        if only_available:
            stmt = stmt.where(
                FoodDonation.status.in_([DonationStatus.PUBLISHED, DonationStatus.REQUESTED]),
                FoodDonation.remaining_quantity > Decimal("0"),
                FoodDonation.expires_at > utc_now(),
            )
        elif status is not None:
            stmt = stmt.where(FoodDonation.status == status)

        if category:
            stmt = stmt.where(FoodDonation.category.ilike(category.strip()))
        if city:
            stmt = stmt.where(FoodDonation.city.ilike(f"%{city.strip()}%"))
        if dietary_type is not None:
            stmt = stmt.where(FoodDonation.dietary_type == dietary_type)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    FoodDonation.title.ilike(pattern),
                    FoodDonation.description.ilike(pattern),
                    FoodDonation.category.ilike(pattern),
                    FoodDonation.city.ilike(pattern),
                    FoodDonation.batch_code.ilike(pattern),
                )
            )
        stmt = stmt.order_by(FoodDonation.created_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())


class RequestRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, request_id: int) -> DonationRequest | None:
        return self.db.execute(
            select(DonationRequest)
            .options(
                joinedload(DonationRequest.donation).joinedload(FoodDonation.organization),
                joinedload(DonationRequest.ngo_organization),
                joinedload(DonationRequest.requested_by),
            )
            .where(DonationRequest.id == request_id)
        ).unique().scalar_one_or_none()

    def create(self, **fields) -> DonationRequest:
        req = DonationRequest(**fields)
        self.db.add(req)
        self.db.flush()
        return req

    def find_active_by_donation_and_ngo(
        self,
        donation_id: int,
        ngo_org_id: int,
    ) -> DonationRequest | None:
        return self.db.execute(
            select(DonationRequest).where(
                DonationRequest.donation_id == donation_id,
                DonationRequest.ngo_org_id == ngo_org_id,
                DonationRequest.status.in_(
                    [DonationRequestStatus.PENDING, DonationRequestStatus.APPROVED]
                ),
            )
        ).scalar_one_or_none()

    def list_requests(
        self,
        *,
        status: DonationRequestStatus | None = None,
        ngo_org_id: int | None = None,
        donor_org_id: int | None = None,
        donation_id: int | None = None,
    ) -> list[DonationRequest]:
        stmt = (
            select(DonationRequest)
            .join(FoodDonation, DonationRequest.donation_id == FoodDonation.id)
            .options(
                joinedload(DonationRequest.donation).joinedload(FoodDonation.organization),
                joinedload(DonationRequest.ngo_organization),
                joinedload(DonationRequest.requested_by),
            )
        )
        if status is not None:
            stmt = stmt.where(DonationRequest.status == status)
        if ngo_org_id is not None:
            stmt = stmt.where(DonationRequest.ngo_org_id == ngo_org_id)
        if donor_org_id is not None:
            stmt = stmt.where(FoodDonation.organization_id == donor_org_id)
        if donation_id is not None:
            stmt = stmt.where(DonationRequest.donation_id == donation_id)
        stmt = stmt.order_by(DonationRequest.created_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())

    def get_assignment_for_request(self, request_id: int) -> PickupAssignment | None:
        return self.db.execute(
            select(PickupAssignment)
            .options(joinedload(PickupAssignment.volunteer))
            .where(PickupAssignment.request_id == request_id)
            .order_by(PickupAssignment.created_at.desc())
        ).scalars().first()


class AssignmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, assignment_id: int) -> PickupAssignment | None:
        return self.db.execute(
            select(PickupAssignment)
            .options(
                joinedload(PickupAssignment.donation).joinedload(FoodDonation.organization),
                joinedload(PickupAssignment.request).joinedload(DonationRequest.ngo_organization),
                joinedload(PickupAssignment.volunteer),
            )
            .where(PickupAssignment.id == assignment_id)
        ).unique().scalar_one_or_none()

    def create(self, **fields) -> PickupAssignment:
        assignment = PickupAssignment(**fields)
        self.db.add(assignment)
        self.db.flush()
        return assignment

    def list_assignments(
        self,
        *,
        status: AssignmentStatus | None = None,
        volunteer_id: int | None = None,
        donor_org_id: int | None = None,
        ngo_org_id: int | None = None,
        only_open: bool = False,
    ) -> list[PickupAssignment]:
        stmt = (
            select(PickupAssignment)
            .join(FoodDonation, PickupAssignment.donation_id == FoodDonation.id)
            .outerjoin(DonationRequest, PickupAssignment.request_id == DonationRequest.id)
            .options(
                joinedload(PickupAssignment.donation).joinedload(FoodDonation.organization),
                joinedload(PickupAssignment.request).joinedload(DonationRequest.ngo_organization),
                joinedload(PickupAssignment.volunteer),
            )
        )
        if only_open:
            stmt = stmt.where(PickupAssignment.status == AssignmentStatus.OPEN)
        elif status is not None:
            stmt = stmt.where(PickupAssignment.status == status)
        if volunteer_id is not None:
            stmt = stmt.where(PickupAssignment.volunteer_id == volunteer_id)
        if donor_org_id is not None:
            stmt = stmt.where(FoodDonation.organization_id == donor_org_id)
        if ngo_org_id is not None:
            stmt = stmt.where(DonationRequest.ngo_org_id == ngo_org_id)
        stmt = stmt.order_by(PickupAssignment.created_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())


class AdminRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_users(self) -> list[User]:
        return list(
            self.db.execute(
                select(User)
                .options(joinedload(User.role), joinedload(User.organization))
                .order_by(User.created_at.desc())
            ).scalars().unique().all()
        )

    def list_volunteers(self) -> list[User]:
        return list(
            self.db.execute(
                select(User)
                .join(Role, User.role_id == Role.id)
                .options(joinedload(User.volunteer_profile), joinedload(User.role))
                .where(Role.name == RoleName.VOLUNTEER, User.is_active.is_(True))
                .order_by(User.full_name.asc())
            ).scalars().unique().all()
        )

    def list_notifications(self, user_id: int, limit: int = 30) -> list[Notification]:
        return list(
            self.db.execute(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc())
                .limit(limit)
            ).scalars().all()
        )

    def list_activity_logs(
        self,
        *,
        actor_user_id: int | None = None,
        organization_id: int | None = None,
        limit: int = 25,
    ) -> list[ActivityLog]:
        stmt = select(ActivityLog).options(joinedload(ActivityLog.actor))
        if actor_user_id is not None:
            stmt = stmt.where(ActivityLog.actor_user_id == actor_user_id)
        if organization_id is not None:
            stmt = stmt.where(ActivityLog.organization_id == organization_id)
        stmt = stmt.order_by(ActivityLog.created_at.desc()).limit(limit)
        return list(self.db.execute(stmt).scalars().unique().all())

    def count_scalar(self, stmt) -> int:
        return int(self.db.execute(stmt).scalar() or 0)

    def sum_decimal(self, stmt) -> float:
        return float(self.db.execute(stmt).scalar() or 0)

    def org_count(self) -> int:
        return self.count_scalar(select(func.count(Organization.id)))
