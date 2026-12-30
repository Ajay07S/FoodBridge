from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import PRIVILEGED_ROLES
from app.models.enums import AssignmentStatus, DonationStatus, RoleName
from app.models.identity import VolunteerProfile, User
from app.models.logistics import PickupAssignment
from app.models.mixins import utc_now
from app.repositories.platform_repository import PlatformRepository
from app.repositories.user_repository import UserRepository
from app.repositories.workflow_repository import AssignmentRepository
from app.schemas.workflow import (
    AssignVolunteerPayload,
    AssignmentActionPayload,
    PickupAssignmentResponse,
)


def to_assignment_response(assignment: PickupAssignment) -> PickupAssignmentResponse:
    donation = assignment.donation
    req = assignment.request
    ngo_org = req.ngo_organization if req else None
    return PickupAssignmentResponse(
        id=assignment.id,
        donation_id=assignment.donation_id,
        donation_title=donation.title if donation else None,
        donation_batch_code=donation.batch_code if donation else None,
        donation_category=donation.category if donation else None,
        donation_quantity=donation.quantity if donation else None,
        donation_unit=donation.unit if donation else None,
        pickup_address=donation.pickup_address if donation else None,
        pickup_city=donation.city if donation else None,
        pickup_window_start=donation.pickup_window_start if donation else None,
        pickup_window_end=donation.pickup_window_end if donation else None,
        donor_org_name=donation.organization.name if donation and donation.organization else None,
        request_id=assignment.request_id,
        requested_quantity=req.requested_quantity if req else None,
        ngo_org_name=ngo_org.name if ngo_org else None,
        delivery_address=f"{ngo_org.address_line}, {ngo_org.city}" if ngo_org else None,
        volunteer_id=assignment.volunteer_id,
        volunteer_name=assignment.volunteer.full_name if assignment.volunteer else None,
        status=assignment.status,
        scheduled_pickup_at=assignment.scheduled_pickup_at,
        actual_pickup_at=assignment.actual_pickup_at,
        delivered_at=assignment.delivered_at,
        estimated_distance_km=assignment.estimated_distance_km,
        failure_reason=assignment.failure_reason,
        notes=assignment.notes,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


class AssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.assignments = AssignmentRepository(db)
        self.users = UserRepository(db)
        self.platform = PlatformRepository(db)

    def list_assignments(
        self,
        *,
        current_user: User,
        status: AssignmentStatus | None = None,
    ) -> list[PickupAssignmentResponse]:
        if current_user.role.name in PRIVILEGED_ROLES:
            items = self.assignments.list_assignments(status=status)
        elif current_user.role.name == RoleName.VOLUNTEER:
            items = self.assignments.list_assignments(
                status=status,
                volunteer_id=current_user.id,
            )
        elif current_user.role.name == RoleName.DONOR:
            if current_user.organization_id is None:
                return []
            items = self.assignments.list_assignments(
                status=status,
                donor_org_id=current_user.organization_id,
            )
        else:
            if current_user.organization_id is None:
                return []
            items = self.assignments.list_assignments(
                status=status,
                ngo_org_id=current_user.organization_id,
            )
        return [to_assignment_response(item) for item in items]

    def list_available(self) -> list[PickupAssignmentResponse]:
        items = self.assignments.list_assignments(only_open=True)
        return [to_assignment_response(item) for item in items]

    def assign_volunteer(
        self,
        assignment_id: int,
        payload: AssignVolunteerPayload,
        *,
        current_user: User,
    ) -> PickupAssignmentResponse:
        assignment = self.assignments.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError("Pickup assignment not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_donor_owner = (
            current_user.role.name == RoleName.DONOR
            and current_user.organization_id == assignment.donation.organization_id
        )
        if not (is_privileged or is_donor_owner):
            raise ForbiddenError("Only the donor or an administrator can assign a volunteer")
        if assignment.status not in {AssignmentStatus.OPEN, AssignmentStatus.ASSIGNED}:
            raise BadRequestError("This assignment can no longer be reassigned")

        volunteer = self.users.get_by_id(payload.volunteer_id)
        if volunteer is None or not volunteer.is_active or volunteer.role.name != RoleName.VOLUNTEER:
            raise BadRequestError("Selected user is not an active volunteer")

        assignment.volunteer_id = volunteer.id
        assignment.assigned_by_id = current_user.id
        assignment.status = AssignmentStatus.ASSIGNED
        if payload.scheduled_pickup_at is not None:
            assignment.scheduled_pickup_at = payload.scheduled_pickup_at
        if payload.notes:
            assignment.notes = payload.notes
        assignment.donation.status = DonationStatus.ASSIGNED

        self.platform.create_notification(
            user_id=volunteer.id,
            notification_type="PICKUP_ASSIGNED",
            title="New Pickup Assigned",
            message=f"You have been assigned pickup #{assignment.id} for '{assignment.donation.title}'.",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
        )
        self.platform.log_activity(
            action="VOLUNTEER_ASSIGNED",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
            actor_user_id=current_user.id,
            organization_id=assignment.donation.organization_id,
            details={"volunteer_id": volunteer.id},
        )
        self.db.commit()
        loaded = self.assignments.get_by_id(assignment.id)
        assert loaded is not None
        return to_assignment_response(loaded)

    def accept_assignment(
        self,
        assignment_id: int,
        *,
        current_user: User,
    ) -> PickupAssignmentResponse:
        if current_user.role.name != RoleName.VOLUNTEER:
            raise ForbiddenError("Only volunteers can accept pickup assignments")

        assignment = self.assignments.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError("Pickup assignment not found")

        if assignment.status == AssignmentStatus.OPEN:
            assignment.volunteer_id = current_user.id
        elif (
            assignment.status == AssignmentStatus.ASSIGNED
            and assignment.volunteer_id == current_user.id
        ):
            pass
        else:
            raise ConflictError("This pickup assignment is already claimed or unavailable")

        assignment.status = AssignmentStatus.ACCEPTED
        assignment.donation.status = DonationStatus.ASSIGNED

        self.platform.create_notification(
            user_id=assignment.donation.donor_id,
            notification_type="PICKUP_ACCEPTED",
            title="Volunteer Accepted Pickup",
            message=f"{current_user.full_name} accepted pickup for '{assignment.donation.title}'.",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
        )
        self.platform.log_activity(
            action="PICKUP_ACCEPTED",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
            actor_user_id=current_user.id,
            organization_id=assignment.donation.organization_id,
        )
        self.db.commit()
        loaded = self.assignments.get_by_id(assignment.id)
        assert loaded is not None
        return to_assignment_response(loaded)

    def confirm_pickup(
        self,
        assignment_id: int,
        payload: AssignmentActionPayload,
        *,
        current_user: User,
    ) -> PickupAssignmentResponse:
        assignment = self.assignments.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError("Pickup assignment not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_assigned_volunteer = assignment.volunteer_id == current_user.id
        if not (is_privileged or is_assigned_volunteer):
            raise ForbiddenError("Only the assigned volunteer can confirm pickup")
        if assignment.status not in {AssignmentStatus.ASSIGNED, AssignmentStatus.ACCEPTED}:
            raise BadRequestError("Assignment must be ASSIGNED or ACCEPTED before pickup")

        assignment.status = AssignmentStatus.PICKED_UP
        assignment.actual_pickup_at = utc_now()
        if payload.notes:
            assignment.notes = payload.notes
        assignment.donation.status = DonationStatus.PICKED_UP

        if assignment.request is not None:
            self.platform.create_notification(
                user_id=assignment.request.requested_by_id,
                notification_type="FOOD_PICKED_UP",
                title="Food Picked Up",
                message=f"Your donation '{assignment.donation.title}' is on the way!",
                entity_type="pickup_assignment",
                entity_id=assignment.id,
            )
        self.platform.log_activity(
            action="PICKUP_CONFIRMED",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
            actor_user_id=current_user.id,
            organization_id=assignment.donation.organization_id,
        )
        self.db.commit()
        loaded = self.assignments.get_by_id(assignment.id)
        assert loaded is not None
        return to_assignment_response(loaded)

    def confirm_delivery(
        self,
        assignment_id: int,
        payload: AssignmentActionPayload,
        *,
        current_user: User,
    ) -> PickupAssignmentResponse:
        assignment = self.assignments.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError("Pickup assignment not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_assigned_volunteer = assignment.volunteer_id == current_user.id
        if not (is_privileged or is_assigned_volunteer):
            raise ForbiddenError("Only the assigned volunteer can confirm delivery")
        if assignment.status != AssignmentStatus.PICKED_UP:
            raise BadRequestError("Pickup must be confirmed before marking delivery")

        assignment.status = AssignmentStatus.DELIVERED
        assignment.delivered_at = utc_now()
        if payload.notes:
            assignment.notes = payload.notes
        assignment.donation.status = DonationStatus.DELIVERED

        if assignment.volunteer_id is not None:
            profile = self.db.query(VolunteerProfile).filter(
                VolunteerProfile.user_id == assignment.volunteer_id
            ).first()
            if profile is not None:
                profile.total_deliveries += 1

        if assignment.request is not None:
            self.platform.create_notification(
                user_id=assignment.request.requested_by_id,
                notification_type="FOOD_DELIVERED",
                title="Delivery Arrived — Please Confirm Receipt",
                message=f"'{assignment.donation.title}' has been delivered. Please confirm receipt.",
                entity_type="donation_request",
                entity_id=assignment.request.id,
            )
        self.platform.log_activity(
            action="DELIVERY_CONFIRMED",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
            actor_user_id=current_user.id,
            organization_id=assignment.donation.organization_id,
        )
        self.db.commit()
        loaded = self.assignments.get_by_id(assignment.id)
        assert loaded is not None
        return to_assignment_response(loaded)

    def fail_assignment(
        self,
        assignment_id: int,
        payload: AssignmentActionPayload,
        *,
        current_user: User,
    ) -> PickupAssignmentResponse:
        assignment = self.assignments.get_by_id(assignment_id)
        if assignment is None:
            raise NotFoundError("Pickup assignment not found")

        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        is_assigned_volunteer = assignment.volunteer_id == current_user.id
        if not (is_privileged or is_assigned_volunteer):
            raise ForbiddenError("Only the assigned volunteer can report a failed pickup")
        if assignment.status in {AssignmentStatus.DELIVERED, AssignmentStatus.CANCELLED}:
            raise BadRequestError("Cannot fail a delivered or cancelled assignment")

        assignment.status = AssignmentStatus.FAILED
        assignment.failure_reason = payload.failure_reason or "Unspecified failure"
        self.platform.log_activity(
            action="PICKUP_FAILED",
            entity_type="pickup_assignment",
            entity_id=assignment.id,
            actor_user_id=current_user.id,
            details={"reason": assignment.failure_reason},
        )
        self.db.commit()
        loaded = self.assignments.get_by_id(assignment.id)
        assert loaded is not None
        return to_assignment_response(loaded)
