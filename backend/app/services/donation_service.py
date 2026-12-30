from datetime import timezone
import secrets

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.permissions import PRIVILEGED_ROLES, ensure_org_access
from app.models.donations import FoodDonation
from app.models.enums import (
    AssignmentStatus,
    DietaryType,
    DonationRequestStatus,
    DonationStatus,
    RoleName,
)
from app.models.identity import User
from app.models.mixins import utc_now
from app.repositories.platform_repository import PlatformRepository
from app.repositories.workflow_repository import (
    AssignmentRepository,
    DonationRepository,
    RequestRepository,
)
from app.schemas.workflow import DonationCreate, DonationResponse, DonationUpdate


def to_donation_response(donation: FoodDonation) -> DonationResponse:
    return DonationResponse(
        id=donation.id,
        donor_id=donation.donor_id,
        organization_id=donation.organization_id,
        organization_name=donation.organization.name if donation.organization else None,
        donor_name=donation.donor.full_name if donation.donor else None,
        batch_code=donation.batch_code,
        title=donation.title,
        description=donation.description,
        category=donation.category,
        quantity=donation.quantity,
        remaining_quantity=donation.remaining_quantity,
        unit=donation.unit,
        dietary_type=donation.dietary_type,
        allergens=donation.allergens,
        storage_requirement=donation.storage_requirement,
        prepared_at=donation.prepared_at,
        expires_at=donation.expires_at,
        pickup_window_start=donation.pickup_window_start,
        pickup_window_end=donation.pickup_window_end,
        pickup_address=donation.pickup_address,
        city=donation.city,
        latitude=donation.latitude,
        longitude=donation.longitude,
        status=donation.status,
        request_count=len(donation.requests) if donation.requests is not None else 0,
        created_at=donation.created_at,
        updated_at=donation.updated_at,
    )


def _as_utc(dt):
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


class DonationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.donations = DonationRepository(db)
        self.requests = RequestRepository(db)
        self.assignments = AssignmentRepository(db)
        self.platform = PlatformRepository(db)

    def _generate_batch_code(self) -> str:
        stamp = utc_now().strftime("%Y%m%d")
        return f"FL-{stamp}-{secrets.token_hex(2).upper()}"

    def create_donation(
        self,
        payload: DonationCreate,
        *,
        current_user: User,
    ) -> DonationResponse:
        if current_user.role.name not in {RoleName.DONOR, RoleName.ADMIN}:
            raise ForbiddenError("Only donor accounts can create food donations")
        if current_user.organization_id is None:
            raise BadRequestError(
                "Please register and link a donor organization before creating donations"
            )
        if _as_utc(payload.expires_at) <= utc_now():
            raise BadRequestError("Expiry time must be in the future")

        data = payload.model_dump(exclude={"publish"})
        status = DonationStatus.PUBLISHED if payload.publish else DonationStatus.DRAFT
        donation = self.donations.create(
            **data,
            donor_id=current_user.id,
            organization_id=current_user.organization_id,
            batch_code=self._generate_batch_code(),
            remaining_quantity=payload.quantity,
            status=status,
        )
        self.platform.log_activity(
            action="DONATION_CREATED",
            entity_type="food_donation",
            entity_id=donation.id,
            actor_user_id=current_user.id,
            organization_id=current_user.organization_id,
            details={"status": status.value, "quantity": str(payload.quantity)},
        )
        self.db.commit()
        loaded = self.donations.get_by_id(donation.id)
        assert loaded is not None
        return to_donation_response(loaded)

    def list_donations(
        self,
        *,
        current_user: User | None,
        status: DonationStatus | None = None,
        category: str | None = None,
        city: str | None = None,
        dietary_type: DietaryType | None = None,
        search: str | None = None,
        mine_only: bool = False,
        only_available: bool = False,
    ) -> list[DonationResponse]:
        org_filter: int | None = None
        include_drafts = False
        if current_user is not None:
            if mine_only and current_user.organization_id is not None:
                org_filter = current_user.organization_id
                include_drafts = True
            elif current_user.role.name in PRIVILEGED_ROLES:
                include_drafts = True

        items = self.donations.list_donations(
            status=status,
            category=category,
            city=city,
            dietary_type=dietary_type,
            search=search,
            organization_id=org_filter,
            only_available=only_available,
            include_drafts=include_drafts,
        )
        return [to_donation_response(item) for item in items]

    def get_donation(
        self,
        donation_id: int,
        *,
        current_user: User | None,
    ) -> DonationResponse:
        donation = self.donations.get_by_id(donation_id)
        if donation is None:
            raise NotFoundError("Donation not found")
        if donation.status == DonationStatus.DRAFT:
            if current_user is None:
                raise ForbiddenError("Authentication required to view draft donation")
            ensure_org_access(current_user, donation.organization_id)
        return to_donation_response(donation)

    def update_donation(
        self,
        donation_id: int,
        payload: DonationUpdate,
        *,
        current_user: User,
    ) -> DonationResponse:
        donation = self.donations.get_by_id(donation_id)
        if donation is None:
            raise NotFoundError("Donation not found")
        ensure_org_access(current_user, donation.organization_id)

        if donation.status not in {DonationStatus.DRAFT, DonationStatus.PUBLISHED}:
            raise BadRequestError("Only DRAFT or PUBLISHED donations can be edited")

        changes = payload.model_dump(exclude_unset=True)
        if "quantity" in changes and changes["quantity"] is not None:
            committed = donation.quantity - donation.remaining_quantity
            if changes["quantity"] < committed:
                raise BadRequestError("Quantity cannot be less than already approved amount")
            donation.remaining_quantity = changes["quantity"] - committed

        for field, value in changes.items():
            setattr(donation, field, value)

        self.platform.log_activity(
            action="DONATION_UPDATED",
            entity_type="food_donation",
            entity_id=donation.id,
            actor_user_id=current_user.id,
            organization_id=donation.organization_id,
            details={"fields": sorted(changes.keys())},
        )
        self.db.commit()
        loaded = self.donations.get_by_id(donation.id)
        assert loaded is not None
        return to_donation_response(loaded)

    def publish_donation(
        self,
        donation_id: int,
        *,
        current_user: User,
    ) -> DonationResponse:
        donation = self.donations.get_by_id(donation_id)
        if donation is None:
            raise NotFoundError("Donation not found")
        ensure_org_access(current_user, donation.organization_id)

        if donation.status != DonationStatus.DRAFT:
            raise BadRequestError("Only DRAFT donations can be published")
        if _as_utc(donation.expires_at) <= utc_now():
            raise BadRequestError("Cannot publish an expired donation")

        donation.status = DonationStatus.PUBLISHED
        self.platform.log_activity(
            action="DONATION_PUBLISHED",
            entity_type="food_donation",
            entity_id=donation.id,
            actor_user_id=current_user.id,
            organization_id=donation.organization_id,
        )
        self.db.commit()
        loaded = self.donations.get_by_id(donation.id)
        assert loaded is not None
        return to_donation_response(loaded)

    def cancel_donation(
        self,
        donation_id: int,
        *,
        current_user: User,
    ) -> DonationResponse:
        donation = self.donations.get_by_id(donation_id)
        if donation is None:
            raise NotFoundError("Donation not found")
        ensure_org_access(current_user, donation.organization_id)

        if donation.status in {
            DonationStatus.PICKED_UP,
            DonationStatus.DELIVERED,
            DonationStatus.COMPLETED,
            DonationStatus.CANCELLED,
        }:
            raise BadRequestError("This donation can no longer be cancelled")

        donation.status = DonationStatus.CANCELLED
        for req in donation.requests:
            if req.status in {DonationRequestStatus.PENDING, DonationRequestStatus.APPROVED}:
                req.status = DonationRequestStatus.CANCELLED
        for assignment in self.assignments.list_assignments():
            if assignment.donation_id == donation.id and assignment.status in {
                AssignmentStatus.OPEN,
                AssignmentStatus.ASSIGNED,
                AssignmentStatus.ACCEPTED,
            }:
                assignment.status = AssignmentStatus.CANCELLED

        self.platform.log_activity(
            action="DONATION_CANCELLED",
            entity_type="food_donation",
            entity_id=donation.id,
            actor_user_id=current_user.id,
            organization_id=donation.organization_id,
        )
        self.db.commit()
        loaded = self.donations.get_by_id(donation.id)
        assert loaded is not None
        return to_donation_response(loaded)
