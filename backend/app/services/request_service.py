from datetime import timezone

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import PRIVILEGED_ROLES
from app.models.donations import DonationRequest
from app.models.enums import (
    AssignmentStatus,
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
from app.schemas.workflow import (
    DonationRequestCreate,
    DonationRequestResponse,
    RequestDecisionPayload,
)


def _as_utc(dt):
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def to_request_response(
    req: DonationRequest,
    *,
    assignment_repo: RequestRepository,
) -> DonationRequestResponse:
    assignment = assignment_repo.get_assignment_for_request(req.id)
    donation = req.donation
    return DonationRequestResponse(
        id=req.id,
        donation_id=req.donation_id,
        donation_title=donation.title if donation else None,
        donation_batch_code=donation.batch_code if donation else None,
        donation_status=donation.status if donation else None,
        donation_unit=donation.unit if donation else None,
        pickup_address=donation.pickup_address if donation else None,
        pickup_city=donation.city if donation else None,
        donor_org_name=donation.organization.name if donation and donation.organization else None,
        ngo_org_id=req.ngo_org_id,
        ngo_org_name=req.ngo_organization.name if req.ngo_organization else None,
        requested_by_id=req.requested_by_id,
        requested_by_name=req.requested_by.full_name if req.requested_by else None,
        reviewed_by_id=req.reviewed_by_id,
        requested_quantity=req.requested_quantity,
        notes=req.notes,
        review_notes=req.review_notes,
        status=req.status,
        assignment_id=assignment.id if assignment else None,
        assignment_status=assignment.status if assignment else None,
        volunteer_name=assignment.volunteer.full_name if assignment and assignment.volunteer else None,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


class RequestService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.donations = DonationRepository(db)
        self.requests = RequestRepository(db)
        self.assignments = AssignmentRepository(db)
        self.platform = PlatformRepository(db)

    def create_request(
        self,
        payload: DonationRequestCreate,
        *,
        current_user: User,
    ) -> DonationRequestResponse:
        if current_user.role.name not in {RoleName.NGO, RoleName.ADMIN}:
            raise ForbiddenError("Only NGO accounts can request food donations")
        if current_user.organization_id is None:
            raise BadRequestError("Please link an NGO organization before requesting donations")

        donation = self.donations.get_by_id(payload.donation_id)
        if donation is None:
            raise NotFoundError("Donation not found")
        if donation.status not in {DonationStatus.PUBLISHED, DonationStatus.REQUESTED}:
            raise BadRequestError("This donation is not currently available for requests")
        if _as_utc(donation.expires_at) <= utc_now():
            donation.status = DonationStatus.EXPIRED
            self.db.commit()
            raise BadRequestError("This donation has expired and cannot be requested")
        if payload.requested_quantity > donation.remaining_quantity:
            raise BadRequestError(
                f"Requested quantity exceeds available quantity ({donation.remaining_quantity} {donation.unit})"
            )

        existing = self.requests.find_active_by_donation_and_ngo(
            donation.id,
            current_user.organization_id,
        )
        if existing is not None:
            raise ConflictError("Your organization already has an active request for this donation")

        req = self.requests.create(
            donation_id=donation.id,
            ngo_org_id=current_user.organization_id,
            requested_by_id=current_user.id,
            requested_quantity=payload.requested_quantity,
            notes=payload.notes,
            status=DonationRequestStatus.PENDING,
        )
        if donation.status == DonationStatus.PUBLISHED:
            donation.status = DonationStatus.REQUESTED

        self.platform.create_notification(
            user_id=donation.donor_id,
            notification_type="DONATION_REQUESTED",
            title="New NGO Request Received",
            message=f"Request for {payload.requested_quantity} {donation.unit} of '{donation.title}'.",
            entity_type="donation_request",
            entity_id=req.id,
        )
        self.platform.log_activity(
            action="DONATION_REQUEST_CREATED",
            entity_type="donation_request",
            entity_id=req.id,
            actor_user_id=current_user.id,
            organization_id=current_user.organization_id,
            details={"donation_id": donation.id, "qty": str(payload.requested_quantity)},
        )
        self.db.commit()
        loaded = self.requests.get_by_id(req.id)
        assert loaded is not None
        return to_request_response(loaded, assignment_repo=self.requests)

    def list_requests(
        self,
        *,
        current_user: User,
        status: DonationRequestStatus | None = None,
    ) -> list[DonationRequestResponse]:
        if current_user.role.name in PRIVILEGED_ROLES:
            items = self.requests.list_requests(status=status)
        elif current_user.role.name == RoleName.DONOR:
            if current_user.organization_id is None:
                return []
            items = self.requests.list_requests(
                status=status,
                donor_org_id=current_user.organization_id,
            )
        elif current_user.role.name == RoleName.NGO:
            if current_user.organization_id is None:
                return []
            items = self.requests.list_requests(
                status=status,
                ngo_org_id=current_user.organization_id,
            )
        else:
            raise ForbiddenError("Volunteers cannot list NGO donation requests")

        return [to_request_response(item, assignment_repo=self.requests) for item in items]

    def get_request(self, request_id: int, *, current_user: User) -> DonationRequestResponse:
        req = self.requests.get_by_id(request_id)
        if req is None:
            raise NotFoundError("Donation request not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_donor = current_user.organization_id == req.donation.organization_id
        is_ngo = current_user.organization_id == req.ngo_org_id
        if not (is_privileged or is_donor or is_ngo):
            raise ForbiddenError("You are not authorized to view this request")

        return to_request_response(req, assignment_repo=self.requests)

    def approve_request(
        self,
        request_id: int,
        payload: RequestDecisionPayload,
        *,
        current_user: User,
    ) -> DonationRequestResponse:
        req = self.requests.get_by_id(request_id)
        if req is None:
            raise NotFoundError("Donation request not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_donor_owner = (
            current_user.role.name == RoleName.DONOR
            and current_user.organization_id == req.donation.organization_id
        )
        if not (is_privileged or is_donor_owner):
            raise ForbiddenError("Only the owning donor or an administrator can approve requests")
        if req.status != DonationRequestStatus.PENDING:
            raise BadRequestError("Only PENDING requests can be approved")

        donation = req.donation
        if req.requested_quantity > donation.remaining_quantity:
            raise BadRequestError("Insufficient remaining quantity to approve this request")

        req.status = DonationRequestStatus.APPROVED
        req.reviewed_by_id = current_user.id
        req.review_notes = payload.review_notes

        donation.remaining_quantity = donation.remaining_quantity - req.requested_quantity
        donation.status = DonationStatus.APPROVED

        # Automatically create an OPEN pickup assignment for volunteer dispatch
        assignment = self.assignments.create(
            donation_id=donation.id,
            request_id=req.id,
            status=AssignmentStatus.OPEN,
            scheduled_pickup_at=donation.pickup_window_start,
            notes=f"Pickup for approved request #{req.id}",
        )

        self.platform.create_notification(
            user_id=req.requested_by_id,
            notification_type="REQUEST_APPROVED",
            title="Donation Request Approved",
            message=f"Your request for '{donation.title}' was approved. Pickup assignment #{assignment.id} is ready.",
            entity_type="donation_request",
            entity_id=req.id,
        )
        self.platform.log_activity(
            action="DONATION_REQUEST_APPROVED",
            entity_type="donation_request",
            entity_id=req.id,
            actor_user_id=current_user.id,
            organization_id=donation.organization_id,
            details={"assignment_id": assignment.id},
        )
        self.db.commit()
        loaded = self.requests.get_by_id(req.id)
        assert loaded is not None
        return to_request_response(loaded, assignment_repo=self.requests)

    def reject_request(
        self,
        request_id: int,
        payload: RequestDecisionPayload,
        *,
        current_user: User,
    ) -> DonationRequestResponse:
        req = self.requests.get_by_id(request_id)
        if req is None:
            raise NotFoundError("Donation request not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_donor_owner = (
            current_user.role.name == RoleName.DONOR
            and current_user.organization_id == req.donation.organization_id
        )
        if not (is_privileged or is_donor_owner):
            raise ForbiddenError("Only the owning donor or an administrator can reject requests")
        if req.status != DonationRequestStatus.PENDING:
            raise BadRequestError("Only PENDING requests can be rejected")

        req.status = DonationRequestStatus.REJECTED
        req.reviewed_by_id = current_user.id
        req.review_notes = payload.review_notes

        donation = req.donation
        other_active = self.requests.list_requests(donation_id=donation.id)
        has_other_pending_or_approved = any(
            item.id != req.id
            and item.status in {DonationRequestStatus.PENDING, DonationRequestStatus.APPROVED}
            for item in other_active
        )
        if not has_other_pending_or_approved and donation.status == DonationStatus.REQUESTED:
            donation.status = DonationStatus.PUBLISHED

        self.platform.create_notification(
            user_id=req.requested_by_id,
            notification_type="REQUEST_REJECTED",
            title="Donation Request Rejected",
            message=f"Your request for '{donation.title}' was rejected.",
            entity_type="donation_request",
            entity_id=req.id,
        )
        self.platform.log_activity(
            action="DONATION_REQUEST_REJECTED",
            entity_type="donation_request",
            entity_id=req.id,
            actor_user_id=current_user.id,
            organization_id=donation.organization_id,
        )
        self.db.commit()
        loaded = self.requests.get_by_id(req.id)
        assert loaded is not None
        return to_request_response(loaded, assignment_repo=self.requests)

    def confirm_receipt(
        self,
        request_id: int,
        payload: RequestDecisionPayload,
        *,
        current_user: User,
    ) -> DonationRequestResponse:
        req = self.requests.get_by_id(request_id)
        if req is None:
            raise NotFoundError("Donation request not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_receiving_ngo = (
            current_user.role.name == RoleName.NGO
            and current_user.organization_id == req.ngo_org_id
        )
        if not (is_privileged or is_receiving_ngo):
            raise ForbiddenError("Only the receiving NGO can confirm food receipt")
        if req.status != DonationRequestStatus.APPROVED:
            raise BadRequestError("Only APPROVED requests can be marked received")

        assignment = self.requests.get_assignment_for_request(req.id)
        if assignment is None or assignment.status != AssignmentStatus.DELIVERED:
            raise BadRequestError("Volunteer must confirm delivery before NGO confirms receipt")

        req.status = DonationRequestStatus.COMPLETED
        if payload.review_notes:
            req.review_notes = payload.review_notes

        donation = req.donation
        all_reqs = self.requests.list_requests(donation_id=donation.id)
        has_open_approved = any(
            item.id != req.id and item.status == DonationRequestStatus.APPROVED
            for item in all_reqs
        )
        if not has_open_approved:
            donation.status = DonationStatus.COMPLETED

        self.platform.create_notification(
            user_id=donation.donor_id,
            notification_type="DONATION_COMPLETED",
            title="Food Receipt Confirmed",
            message=f"{req.ngo_organization.name} confirmed receipt of '{donation.title}'.",
            entity_type="donation",
            entity_id=donation.id,
        )
        if assignment.volunteer_id is not None:
            self.platform.create_notification(
                user_id=assignment.volunteer_id,
                notification_type="DELIVERY_COMPLETED",
                title="Delivery Completed",
                message=f"Receipt confirmed for pickup #{assignment.id}. Thank you!",
                entity_type="pickup_assignment",
                entity_id=assignment.id,
            )

        self.platform.log_activity(
            action="RECEIPT_CONFIRMED",
            entity_type="donation_request",
            entity_id=req.id,
            actor_user_id=current_user.id,
            organization_id=req.ngo_org_id,
            details={"donation_id": donation.id, "assignment_id": assignment.id},
        )
        self.db.commit()
        loaded = self.requests.get_by_id(req.id)
        assert loaded is not None
        return to_request_response(loaded, assignment_repo=self.requests)
