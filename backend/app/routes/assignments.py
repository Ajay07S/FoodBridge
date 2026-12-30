from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_roles
from app.database.session import get_db
from app.models.enums import AssignmentStatus, RoleName
from app.models.identity import User
from app.schemas.workflow import (
    AssignVolunteerPayload,
    AssignmentActionPayload,
    PickupAssignmentResponse,
)
from app.services.assignment_service import AssignmentService

router = APIRouter(prefix="/assignments", tags=["Pickup Assignments"])


@router.get(
    "/available",
    response_model=list[PickupAssignmentResponse],
    summary="List OPEN pickup assignments available for volunteers",
)
def list_available_assignments(
    _: User = Depends(
        require_roles(RoleName.VOLUNTEER, RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> list[PickupAssignmentResponse]:
    return AssignmentService(db).list_available()


@router.get(
    "",
    response_model=list[PickupAssignmentResponse],
    summary="List pickup assignments scoped to current user role",
)
def list_assignments(
    status_filter: AssignmentStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PickupAssignmentResponse]:
    return AssignmentService(db).list_assignments(
        current_user=current_user,
        status=status_filter,
    )


@router.post(
    "/{assignment_id}/assign",
    response_model=PickupAssignmentResponse,
    summary="Assign a volunteer to a pickup (Donor / Admin / Operations Manager)",
)
def assign_volunteer(
    assignment_id: int,
    payload: AssignVolunteerPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupAssignmentResponse:
    return AssignmentService(db).assign_volunteer(
        assignment_id,
        payload,
        current_user=current_user,
    )


@router.post(
    "/{assignment_id}/accept",
    response_model=PickupAssignmentResponse,
    summary="Volunteer accepts an OPEN or assigned pickup",
)
def accept_assignment(
    assignment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupAssignmentResponse:
    return AssignmentService(db).accept_assignment(assignment_id, current_user=current_user)


@router.patch(
    "/{assignment_id}/pickup",
    response_model=PickupAssignmentResponse,
    summary="Assigned volunteer confirms food pickup from donor",
)
def confirm_pickup(
    assignment_id: int,
    payload: AssignmentActionPayload = AssignmentActionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupAssignmentResponse:
    return AssignmentService(db).confirm_pickup(
        assignment_id,
        payload,
        current_user=current_user,
    )


@router.patch(
    "/{assignment_id}/deliver",
    response_model=PickupAssignmentResponse,
    summary="Assigned volunteer confirms food delivery to NGO",
)
def confirm_delivery(
    assignment_id: int,
    payload: AssignmentActionPayload = AssignmentActionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupAssignmentResponse:
    return AssignmentService(db).confirm_delivery(
        assignment_id,
        payload,
        current_user=current_user,
    )


@router.patch(
    "/{assignment_id}/fail",
    response_model=PickupAssignmentResponse,
    summary="Report a failed pickup or delivery",
)
def fail_assignment(
    assignment_id: int,
    payload: AssignmentActionPayload = AssignmentActionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupAssignmentResponse:
    return AssignmentService(db).fail_assignment(
        assignment_id,
        payload,
        current_user=current_user,
    )
