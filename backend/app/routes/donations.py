from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, get_optional_user
from app.database.session import get_db
from app.models.enums import DietaryType, DonationStatus
from app.models.identity import User
from app.schemas.workflow import DonationCreate, DonationResponse, DonationUpdate
from app.services.donation_service import DonationService

router = APIRouter(prefix="/donations", tags=["Donations"])


@router.post(
    "",
    response_model=DonationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new food donation (Donor / Admin)",
)
def create_donation(
    payload: DonationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationResponse:
    return DonationService(db).create_donation(payload, current_user=current_user)


@router.get(
    "",
    response_model=list[DonationResponse],
    summary="Browse and filter food donations",
)
def list_donations(
    status_filter: DonationStatus | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    city: str | None = Query(default=None),
    dietary_type: DietaryType | None = Query(default=None),
    search: str | None = Query(default=None),
    mine_only: bool = Query(default=False),
    only_available: bool = Query(default=False),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[DonationResponse]:
    return DonationService(db).list_donations(
        current_user=current_user,
        status=status_filter,
        category=category,
        city=city,
        dietary_type=dietary_type,
        search=search,
        mine_only=mine_only,
        only_available=only_available,
    )


@router.get(
    "/{donation_id}",
    response_model=DonationResponse,
    summary="Get donation details",
)
def get_donation(
    donation_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> DonationResponse:
    return DonationService(db).get_donation(donation_id, current_user=current_user)


@router.put(
    "/{donation_id}",
    response_model=DonationResponse,
    summary="Edit a DRAFT or PUBLISHED donation",
)
def update_donation(
    donation_id: int,
    payload: DonationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationResponse:
    return DonationService(db).update_donation(
        donation_id,
        payload,
        current_user=current_user,
    )


@router.post(
    "/{donation_id}/publish",
    response_model=DonationResponse,
    summary="Publish a DRAFT donation",
)
def publish_donation(
    donation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationResponse:
    return DonationService(db).publish_donation(donation_id, current_user=current_user)


@router.post(
    "/{donation_id}/cancel",
    response_model=DonationResponse,
    summary="Cancel a donation",
)
def cancel_donation(
    donation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonationResponse:
    return DonationService(db).cancel_donation(donation_id, current_user=current_user)
