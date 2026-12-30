from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import OrganizationStatus, VerificationStatus
from app.models.identity import (
    DonorProfile,
    NGOProfile,
    Organization,
    OrganizationVerification,
    VolunteerProfile,
)


class OrganizationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, org_id: int) -> Organization | None:
        return self.db.execute(
            select(Organization)
            .options(
                joinedload(Organization.donor_profile),
                joinedload(Organization.ngo_profile),
            )
            .where(Organization.id == org_id)
        ).scalar_one_or_none()

    def list_organizations(
        self,
        *,
        status: OrganizationStatus | None = None,
        city: str | None = None,
        only_verified: bool = False,
    ) -> list[Organization]:
        stmt = select(Organization).options(
            joinedload(Organization.donor_profile),
            joinedload(Organization.ngo_profile),
        )
        if only_verified:
            stmt = stmt.where(Organization.status == OrganizationStatus.VERIFIED)
        elif status is not None:
            stmt = stmt.where(Organization.status == status)
        if city:
            stmt = stmt.where(Organization.city.ilike(city.strip()))
        stmt = stmt.order_by(Organization.created_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())

    def create(self, **fields) -> Organization:
        org = Organization(**fields)
        self.db.add(org)
        self.db.flush()
        return org

    def get_donor_profile(self, org_id: int) -> DonorProfile | None:
        return self.db.execute(
            select(DonorProfile).where(DonorProfile.organization_id == org_id)
        ).scalar_one_or_none()

    def get_ngo_profile(self, org_id: int) -> NGOProfile | None:
        return self.db.execute(
            select(NGOProfile).where(NGOProfile.organization_id == org_id)
        ).scalar_one_or_none()

    def get_volunteer_profile(self, user_id: int) -> VolunteerProfile | None:
        return self.db.execute(
            select(VolunteerProfile).where(VolunteerProfile.user_id == user_id)
        ).scalar_one_or_none()

    def create_verification(
        self,
        *,
        organization_id: int,
        submitted_by_id: int,
        document_reference: str | None,
        submission_notes: str | None,
    ) -> OrganizationVerification:
        verification = OrganizationVerification(
            organization_id=organization_id,
            submitted_by_id=submitted_by_id,
            document_reference=document_reference,
            submission_notes=submission_notes,
            status=VerificationStatus.PENDING,
        )
        self.db.add(verification)
        self.db.flush()
        return verification

    def get_verification_by_id(self, verification_id: int) -> OrganizationVerification | None:
        return self.db.execute(
            select(OrganizationVerification).where(OrganizationVerification.id == verification_id)
        ).scalar_one_or_none()

    def list_verifications_for_org(self, org_id: int) -> list[OrganizationVerification]:
        return list(
            self.db.execute(
                select(OrganizationVerification)
                .where(OrganizationVerification.organization_id == org_id)
                .order_by(OrganizationVerification.submitted_at.desc())
            ).scalars().all()
        )
