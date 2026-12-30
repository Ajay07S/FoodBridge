from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.database.session import get_db
from app.models.enums import DonationRequestStatus
from app.models.identity import User
from app.schemas.workflow import (
    DonationRequestCreate,
    DonationRequestResponse,
    RequestDecisionPayload,
)
from app.services.request_service import RequestService

router = APIRouter(prefix="/requests", tags=["Donation Requests"])


@router.post(
    "",
    response_model=DonationRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an NGO request for an available donation",
)
def create_request(
    payload: DonationRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationRequestResponse:
    return RequestService(db).create_request(payload, current_user=current_user)


@router.get(
    "",
    response_model=list[DonationRequestResponse],
    summary="List donation requests scoped to current role",
)
def list_requests(
    status_filter: DonationRequestStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DonationRequestResponse]:
    return RequestService(db).list_requests(current_user=current_user, status=status_filter)


@router.get(
    "/{request_id}",
    response_model=DonationRequestResponse,
    summary="Get donation request details",
)
def get_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationRequestResponse:
    return RequestService(db).get_request(request_id, current_user=current_user)


@router.patch(
    "/{request_id}/approve",
    response_model=DonationRequestResponse,
    summary="Approve a pending NGO request and open a pickup assignment",
)
def approve_request(
    request_id: int,
    payload: RequestDecisionPayload = RequestDecisionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationRequestResponse:
    return RequestService(db).approve_request(request_id, payload, current_user=current_user)


@router.patch(
    "/{request_id}/reject",
    response_model=DonationRequestResponse,
    summary="Reject a pending NGO request",
)
def reject_request(
    request_id: int,
    payload: RequestDecisionPayload = RequestDecisionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationRequestResponse:
    return RequestService(db).reject_request(request_id, payload, current_user=current_user)


@router.patch(
    "/{request_id}/confirm-receipt",
    response_model=DonationRequestResponse,
    summary="NGO confirms food receipt and completes donation",
)
def confirm_receipt(
    request_id: int,
    payload: RequestDecisionPayload = RequestDecisionPayload(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationRequestResponse:
    return RequestService(db).confirm_receipt(request_id, payload, current_user=current_user)
