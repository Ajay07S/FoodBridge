from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import PRIVILEGED_ROLES, ensure_org_access
from app.models.enums import (
    OrganizationStatus,
    RoleName,
    VerificationStatus,
)
from app.models.identity import (
    DonorProfile,
    NGOProfile,
    Organization,
    OrganizationVerification,
    User,
    VolunteerProfile,
)
from app.models.mixins import utc_now
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.platform_repository import PlatformRepository
from app.schemas.organization import (
    DonorProfileUpsert,
    NGOProfileUpsert,
    OrganizationCreate,
    OrganizationStatusUpdate,
    OrganizationUpdate,
    OrganizationVerificationCreate,
    OrganizationVerificationReview,
    VolunteerProfileUpsert,
)


class OrganizationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.orgs = OrganizationRepository(db)
        self.platform = PlatformRepository(db)

    def create_organization(
        self,
        payload: OrganizationCreate,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> Organization:
        is_privileged = current_user.role.name in PRIVILEGED_ROLES
        if not is_privileged and current_user.organization_id is not None:
            raise ConflictError("User is already associated with an organization")

        org = self.orgs.create(
            **payload.model_dump(),
            status=OrganizationStatus.PENDING,
        )
        if not is_privileged:
            current_user.organization_id = org.id
            self.db.flush()

        self.platform.log_activity(
            action="ORGANIZATION_CREATED",
            entity_type="organization",
            entity_id=org.id,
            actor_user_id=current_user.id,
            organization_id=org.id,
            details={"organization_type": org.organization_type.value},
            ip_address=ip_address,
        )
        self.db.commit()
        loaded = self.orgs.get_by_id(org.id)
        assert loaded is not None
        return loaded

    def list_organizations(
        self,
        *,
        current_user: User | None,
        status: OrganizationStatus | None = None,
        city: str | None = None,
    ) -> list[Organization]:
        is_privileged = current_user is not None and current_user.role.name in PRIVILEGED_ROLES
        return self.orgs.list_organizations(
            status=status,
            city=city,
            only_verified=not is_privileged,
        )

    def get_organization(
        self,
        org_id: int,
        *,
        current_user: User | None,
    ) -> Organization:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        if org.status != OrganizationStatus.VERIFIED:
            if current_user is None:
                raise ForbiddenError("Authentication required to view unverified organization")
            ensure_org_access(current_user, org.id)
        return org

    def update_organization(
        self,
        org_id: int,
        payload: OrganizationUpdate,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> Organization:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        ensure_org_access(current_user, org.id)

        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(org, field, value)

        self.platform.log_activity(
            action="ORGANIZATION_UPDATED",
            entity_type="organization",
            entity_id=org.id,
            actor_user_id=current_user.id,
            organization_id=org.id,
            details={"fields": sorted(changes.keys())},
            ip_address=ip_address,
        )
        self.db.commit()
        loaded = self.orgs.get_by_id(org.id)
        assert loaded is not None
        return loaded

    def update_organization_status(
        self,
        org_id: int,
        payload: OrganizationStatusUpdate,
        *,
        actor: User,
        ip_address: str | None = None,
    ) -> Organization:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")

        previous = org.status
        org.status = payload.status
        self.platform.log_activity(
            action="ORGANIZATION_STATUS_CHANGED",
            entity_type="organization",
            entity_id=org.id,
            actor_user_id=actor.id,
            organization_id=org.id,
            details={
                "from": previous.value,
                "to": payload.status.value,
                "reason": payload.reason,
            },
            ip_address=ip_address,
        )
        self.db.commit()
        loaded = self.orgs.get_by_id(org.id)
        assert loaded is not None
        return loaded

    def upsert_donor_profile(
        self,
        org_id: int,
        payload: DonorProfileUpsert,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> DonorProfile:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        ensure_org_access(current_user, org.id)
        if current_user.role.name not in PRIVILEGED_ROLES and current_user.role.name != RoleName.DONOR:
            raise ForbiddenError("Only donor accounts or administrators can manage donor profiles")

        profile = self.orgs.get_donor_profile(org.id)
        if profile is None:
            profile = DonorProfile(organization_id=org.id, **payload.model_dump())
            self.db.add(profile)
        else:
            for field, value in payload.model_dump().items():
                setattr(profile, field, value)

        self.platform.log_activity(
            action="DONOR_PROFILE_UPSERTED",
            entity_type="donor_profile",
            entity_id=org.id,
            actor_user_id=current_user.id,
            organization_id=org.id,
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def upsert_ngo_profile(
        self,
        org_id: int,
        payload: NGOProfileUpsert,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> NGOProfile:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        ensure_org_access(current_user, org.id)
        if current_user.role.name not in PRIVILEGED_ROLES and current_user.role.name != RoleName.NGO:
            raise ForbiddenError("Only NGO accounts or administrators can manage NGO profiles")

        profile = self.orgs.get_ngo_profile(org.id)
        if profile is None:
            profile = NGOProfile(organization_id=org.id, **payload.model_dump())
            self.db.add(profile)
        else:
            for field, value in payload.model_dump().items():
                setattr(profile, field, value)

        self.platform.log_activity(
            action="NGO_PROFILE_UPSERTED",
            entity_type="ngo_profile",
            entity_id=org.id,
            actor_user_id=current_user.id,
            organization_id=org.id,
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def upsert_volunteer_profile(
        self,
        payload: VolunteerProfileUpsert,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> VolunteerProfile:
        if current_user.role.name not in {RoleName.VOLUNTEER, RoleName.ADMIN}:
            raise ForbiddenError("Only volunteer accounts can manage volunteer profiles")

        profile = self.orgs.get_volunteer_profile(current_user.id)
        if profile is None:
            profile = VolunteerProfile(user_id=current_user.id, **payload.model_dump())
            self.db.add(profile)
        else:
            for field, value in payload.model_dump().items():
                setattr(profile, field, value)

        self.platform.log_activity(
            action="VOLUNTEER_PROFILE_UPSERTED",
            entity_type="volunteer_profile",
            entity_id=current_user.id,
            actor_user_id=current_user.id,
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def submit_verification(
        self,
        org_id: int,
        payload: OrganizationVerificationCreate,
        *,
        current_user: User,
        ip_address: str | None = None,
    ) -> OrganizationVerification:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        ensure_org_access(current_user, org.id)

        existing = self.orgs.list_verifications_for_org(org.id)
        if any(item.status == VerificationStatus.PENDING for item in existing):
            raise ConflictError("A verification request is already pending for this organization")

        verification = self.orgs.create_verification(
            organization_id=org.id,
            submitted_by_id=current_user.id,
            document_reference=payload.document_reference,
            submission_notes=payload.submission_notes,
        )
        self.platform.log_activity(
            action="ORGANIZATION_VERIFICATION_SUBMITTED",
            entity_type="organization_verification",
            entity_id=verification.id,
            actor_user_id=current_user.id,
            organization_id=org.id,
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(verification)
        return verification

    def list_verifications(
        self,
        org_id: int,
        *,
        current_user: User,
    ) -> list[OrganizationVerification]:
        org = self.orgs.get_by_id(org_id)
        if org is None:
            raise NotFoundError("Organization not found")
        ensure_org_access(current_user, org.id)
        return self.orgs.list_verifications_for_org(org.id)

    def review_verification(
        self,
        verification_id: int,
        payload: OrganizationVerificationReview,
        *,
        reviewer: User,
        ip_address: str | None = None,
    ) -> OrganizationVerification:
        verification = self.orgs.get_verification_by_id(verification_id)
        if verification is None:
            raise NotFoundError("Verification request not found")
        if verification.status != VerificationStatus.PENDING:
            raise BadRequestError("Verification request has already been reviewed")

        org = self.orgs.get_by_id(verification.organization_id)
        if org is None:
            raise NotFoundError("Organization not found")

        verification.status = payload.status
        verification.review_notes = payload.review_notes
        verification.reviewed_by_id = reviewer.id
        verification.reviewed_at = utc_now()

        if payload.status == VerificationStatus.APPROVED:
            org.status = OrganizationStatus.VERIFIED
            message = f"Your organization '{org.name}' has been verified."
            notif_type = "ORG_VERIFIED"
        else:
            org.status = OrganizationStatus.REJECTED
            message = f"Verification for '{org.name}' was rejected."
            notif_type = "ORG_REJECTED"

        self.platform.create_notification(
            user_id=verification.submitted_by_id,
            notification_type=notif_type,
            title="Organization Verification Update",
            message=message,
            entity_type="organization",
            entity_id=org.id,
        )
        self.platform.log_activity(
            action="ORGANIZATION_VERIFICATION_REVIEWED",
            entity_type="organization_verification",
            entity_id=verification.id,
            actor_user_id=reviewer.id,
            organization_id=org.id,
            details={"status": payload.status.value, "notes": payload.review_notes},
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(verification)
        return verification
