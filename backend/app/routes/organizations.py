from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, get_optional_user, require_roles
from app.database.session import get_db
from app.models.enums import OrganizationStatus, RoleName
from app.models.identity import User
from app.schemas.organization import (
    DonorProfileResponse,
    DonorProfileUpsert,
    NGOProfileResponse,
    NGOProfileUpsert,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationStatusUpdate,
    OrganizationUpdate,
    OrganizationVerificationCreate,
    OrganizationVerificationResponse,
    OrganizationVerificationReview,
    VolunteerProfileResponse,
    VolunteerProfileUpsert,
)
from app.services.organization_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new organization",
)
def create_organization(
    payload: OrganizationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).create_organization(
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return OrganizationResponse.model_validate(org)


@router.get(
    "",
    response_model=list[OrganizationResponse],
    summary="List organizations (verified only unless Admin/Operations Manager)",
)
def list_organizations(
    status_filter: OrganizationStatus | None = Query(default=None, alias="status"),
    city: str | None = Query(default=None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    orgs = OrganizationService(db).list_organizations(
        current_user=current_user,
        status=status_filter,
        city=city,
    )
    return [OrganizationResponse.model_validate(org) for org in orgs]


@router.put(
    "/me/volunteer-profile",
    response_model=VolunteerProfileResponse,
    summary="Create or update the authenticated volunteer's profile",
)
def upsert_volunteer_profile(
    payload: VolunteerProfileUpsert,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VolunteerProfileResponse:
    profile = OrganizationService(db).upsert_volunteer_profile(
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return VolunteerProfileResponse.model_validate(profile)


@router.patch(
    "/verifications/{verification_id}/review",
    response_model=OrganizationVerificationResponse,
    summary="Approve or reject an organization verification (Admin / Operations Manager)",
)
def review_verification(
    verification_id: int,
    payload: OrganizationVerificationReview,
    request: Request,
    reviewer: User = Depends(require_roles(RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)),
    db: Session = Depends(get_db),
) -> OrganizationVerificationResponse:
    verification = OrganizationService(db).review_verification(
        verification_id,
        payload,
        reviewer=reviewer,
        ip_address=_client_ip(request),
    )
    return OrganizationVerificationResponse.model_validate(verification)


@router.get(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="Retrieve organization details",
)
def get_organization(
    org_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).get_organization(org_id, current_user=current_user)
    return OrganizationResponse.model_validate(org)


@router.put(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="Update organization profile",
)
def update_organization(
    org_id: int,
    payload: OrganizationUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).update_organization(
        org_id,
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return OrganizationResponse.model_validate(org)


@router.patch(
    "/{org_id}/status",
    response_model=OrganizationResponse,
    summary="Update organization status (Admin / Operations Manager)",
)
def update_organization_status(
    org_id: int,
    payload: OrganizationStatusUpdate,
    request: Request,
    actor: User = Depends(require_roles(RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).update_organization_status(
        org_id,
        payload,
        actor=actor,
        ip_address=_client_ip(request),
    )
    return OrganizationResponse.model_validate(org)


@router.put(
    "/{org_id}/donor-profile",
    response_model=DonorProfileResponse,
    summary="Create or update an organization's donor profile",
)
def upsert_donor_profile(
    org_id: int,
    payload: DonorProfileUpsert,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DonorProfileResponse:
    profile = OrganizationService(db).upsert_donor_profile(
        org_id,
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return DonorProfileResponse.model_validate(profile)


@router.put(
    "/{org_id}/ngo-profile",
    response_model=NGOProfileResponse,
    summary="Create or update an organization's NGO profile",
)
def upsert_ngo_profile(
    org_id: int,
    payload: NGOProfileUpsert,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NGOProfileResponse:
    profile = OrganizationService(db).upsert_ngo_profile(
        org_id,
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return NGOProfileResponse.model_validate(profile)


@router.post(
    "/{org_id}/verifications",
    response_model=OrganizationVerificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an organization verification request",
)
def submit_verification(
    org_id: int,
    payload: OrganizationVerificationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationVerificationResponse:
    verification = OrganizationService(db).submit_verification(
        org_id,
        payload,
        current_user=current_user,
        ip_address=_client_ip(request),
    )
    return OrganizationVerificationResponse.model_validate(verification)


@router.get(
    "/{org_id}/verifications",
    response_model=list[OrganizationVerificationResponse],
    summary="List verification requests for an organization",
)
def list_verifications(
    org_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationVerificationResponse]:
    items = OrganizationService(db).list_verifications(org_id, current_user=current_user)
    return [OrganizationVerificationResponse.model_validate(item) for item in items]
