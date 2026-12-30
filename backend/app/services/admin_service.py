from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.donations import DonationRequest, FoodDonation
from app.models.enums import (
    AssignmentStatus,
    DonationRequestStatus,
    DonationStatus,
    OrganizationStatus,
    RoleName,
    VerificationStatus,
)
from app.models.identity import OrganizationVerification, User
from app.models.logistics import PickupAssignment
from app.models.mixins import utc_now
from app.models.platform import ActivityLog, Notification
from app.repositories.platform_repository import PlatformRepository
from app.repositories.user_repository import UserRepository
from app.repositories.workflow_repository import AdminRepository
from app.schemas.admin import (
    ActivityLogResponse,
    AdminUserResponse,
    AdminVerificationResponse,
    DashboardSummaryResponse,
    NotificationResponse,
    VolunteerOptionResponse,
)


def _to_activity(log: ActivityLog) -> ActivityLogResponse:
    return ActivityLogResponse(
        id=log.id,
        actor_user_id=log.actor_user_id,
        actor_name=log.actor.full_name if log.actor else None,
        organization_id=log.organization_id,
        action=log.action,
        entity_type=log.entity_type,
        entity_id=log.entity_id,
        details_json=log.details_json,
        created_at=log.created_at,
    )


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.admin = AdminRepository(db)
        self.users = UserRepository(db)
        self.platform = PlatformRepository(db)

    def list_users(self) -> list[AdminUserResponse]:
        users = self.admin.list_users()
        return [
            AdminUserResponse(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                phone=u.phone,
                role=u.role.name,
                organization_id=u.organization_id,
                organization_name=u.organization.name if u.organization else None,
                is_active=u.is_active,
                is_verified=u.is_verified,
                last_login_at=u.last_login_at,
                created_at=u.created_at,
            )
            for u in users
        ]

    def set_user_status(
        self,
        user_id: int,
        *,
        is_active: bool,
        actor: User,
    ) -> AdminUserResponse:
        if user_id == actor.id and not is_active:
            raise BadRequestError("Administrators cannot disable their own account")
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        user.is_active = is_active
        self.platform.log_activity(
            action="USER_STATUS_UPDATED",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=actor.id,
            details={"is_active": is_active},
        )
        self.db.commit()
        loaded = self.users.get_by_id(user.id)
        assert loaded is not None
        return AdminUserResponse(
            id=loaded.id,
            email=loaded.email,
            full_name=loaded.full_name,
            phone=loaded.phone,
            role=loaded.role.name,
            organization_id=loaded.organization_id,
            organization_name=loaded.organization.name if loaded.organization else None,
            is_active=loaded.is_active,
            is_verified=loaded.is_verified,
            last_login_at=loaded.last_login_at,
            created_at=loaded.created_at,
        )

    def list_volunteers(self) -> list[VolunteerOptionResponse]:
        volunteers = self.admin.list_volunteers()
        return [
            VolunteerOptionResponse(
                id=v.id,
                full_name=v.full_name,
                email=v.email,
                phone=v.phone,
                vehicle_type=v.volunteer_profile.vehicle_type.value if v.volunteer_profile else None,
                service_city=v.volunteer_profile.service_city if v.volunteer_profile else None,
                is_available=v.volunteer_profile.is_available if v.volunteer_profile else True,
                total_deliveries=v.volunteer_profile.total_deliveries if v.volunteer_profile else 0,
            )
            for v in volunteers
        ]

    def list_verifications(self) -> list[AdminVerificationResponse]:
        rows = list(
            self.db.execute(
                select(OrganizationVerification)
                .options(
                    joinedload(OrganizationVerification.organization),
                    joinedload(OrganizationVerification.submitted_by),
                )
                .order_by(OrganizationVerification.submitted_at.desc())
            ).scalars().unique().all()
        )
        return [
            AdminVerificationResponse(
                id=v.id,
                organization_id=v.organization_id,
                organization_name=v.organization.name,
                organization_type=v.organization.organization_type,
                organization_city=v.organization.city,
                organization_status=v.organization.status,
                submitted_by_id=v.submitted_by_id,
                submitted_by_name=v.submitted_by.full_name,
                reviewed_by_id=v.reviewed_by_id,
                status=v.status,
                document_reference=v.document_reference,
                submission_notes=v.submission_notes,
                review_notes=v.review_notes,
                submitted_at=v.submitted_at,
                reviewed_at=v.reviewed_at,
            )
            for v in rows
        ]

    def list_activity_logs(self, limit: int = 50) -> list[ActivityLogResponse]:
        return [_to_activity(log) for log in self.admin.list_activity_logs(limit=limit)]

    def list_notifications(self, current_user: User) -> list[NotificationResponse]:
        rows = self.admin.list_notifications(current_user.id)
        return [NotificationResponse.model_validate(row) for row in rows]

    def mark_notification_read(self, notification_id: int, *, current_user: User) -> NotificationResponse:
        notif = self.db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == current_user.id,
            )
        ).scalar_one_or_none()
        if notif is None:
            raise NotFoundError("Notification not found")
        notif.is_read = True
        notif.read_at = utc_now()
        self.db.commit()
        self.db.refresh(notif)
        return NotificationResponse.model_validate(notif)

    def get_dashboard_summary(self, current_user: User) -> DashboardSummaryResponse:
        role = current_user.role.name
        metrics: dict = {}

        if role == RoleName.DONOR:
            org_id = current_user.organization_id
            if org_id is not None:
                metrics = {
                    "total_donations": self.admin.count_scalar(
                        select(func.count(FoodDonation.id)).where(
                            FoodDonation.organization_id == org_id
                        )
                    ),
                    "active_donations": self.admin.count_scalar(
                        select(func.count(FoodDonation.id)).where(
                            FoodDonation.organization_id == org_id,
                            FoodDonation.status.in_(
                                [DonationStatus.PUBLISHED, DonationStatus.REQUESTED, DonationStatus.APPROVED]
                            ),
                        )
                    ),
                    "pending_requests": self.admin.count_scalar(
                        select(func.count(DonationRequest.id))
                        .join(FoodDonation, DonationRequest.donation_id == FoodDonation.id)
                        .where(
                            FoodDonation.organization_id == org_id,
                            DonationRequest.status == DonationRequestStatus.PENDING,
                        )
                    ),
                    "completed_donations": self.admin.count_scalar(
                        select(func.count(FoodDonation.id)).where(
                            FoodDonation.organization_id == org_id,
                            FoodDonation.status == DonationStatus.COMPLETED,
                        )
                    ),
                    "total_quantity_donated": round(
                        self.admin.sum_decimal(
                            select(func.coalesce(func.sum(FoodDonation.quantity), 0)).where(
                                FoodDonation.organization_id == org_id
                            )
                        ),
                        2,
                    ),
                }
            else:
                metrics = {
                    "total_donations": 0,
                    "active_donations": 0,
                    "pending_requests": 0,
                    "completed_donations": 0,
                    "total_quantity_donated": 0.0,
                }
            recent = self.admin.list_activity_logs(organization_id=org_id, limit=10)

        elif role == RoleName.NGO:
            org_id = current_user.organization_id
            metrics = {
                "available_donations": self.admin.count_scalar(
                    select(func.count(FoodDonation.id)).where(
                        FoodDonation.status.in_(
                            [DonationStatus.PUBLISHED, DonationStatus.REQUESTED]
                        ),
                        FoodDonation.remaining_quantity > 0,
                        FoodDonation.expires_at > utc_now(),
                    )
                ),
                "total_requests": self.admin.count_scalar(
                    select(func.count(DonationRequest.id)).where(
                        DonationRequest.ngo_org_id == org_id
                    )
                )
                if org_id
                else 0,
                "approved_requests": self.admin.count_scalar(
                    select(func.count(DonationRequest.id)).where(
                        DonationRequest.ngo_org_id == org_id,
                        DonationRequest.status == DonationRequestStatus.APPROVED,
                    )
                )
                if org_id
                else 0,
                "completed_requests": self.admin.count_scalar(
                    select(func.count(DonationRequest.id)).where(
                        DonationRequest.ngo_org_id == org_id,
                        DonationRequest.status == DonationRequestStatus.COMPLETED,
                    )
                )
                if org_id
                else 0,
                "received_quantity": round(
                    self.admin.sum_decimal(
                        select(func.coalesce(func.sum(DonationRequest.requested_quantity), 0)).where(
                            DonationRequest.ngo_org_id == org_id,
                            DonationRequest.status == DonationRequestStatus.COMPLETED,
                        )
                    ),
                    2,
                )
                if org_id
                else 0.0,
            }
            recent = self.admin.list_activity_logs(organization_id=org_id, limit=10)

        elif role == RoleName.VOLUNTEER:
            metrics = {
                "open_pickups": self.admin.count_scalar(
                    select(func.count(PickupAssignment.id)).where(
                        PickupAssignment.status == AssignmentStatus.OPEN
                    )
                ),
                "active_assignments": self.admin.count_scalar(
                    select(func.count(PickupAssignment.id)).where(
                        PickupAssignment.volunteer_id == current_user.id,
                        PickupAssignment.status.in_(
                            [
                                AssignmentStatus.ASSIGNED,
                                AssignmentStatus.ACCEPTED,
                                AssignmentStatus.PICKED_UP,
                            ]
                        ),
                    )
                ),
                "completed_deliveries": self.admin.count_scalar(
                    select(func.count(PickupAssignment.id)).where(
                        PickupAssignment.volunteer_id == current_user.id,
                        PickupAssignment.status == AssignmentStatus.DELIVERED,
                    )
                ),
                "failed_deliveries": self.admin.count_scalar(
                    select(func.count(PickupAssignment.id)).where(
                        PickupAssignment.volunteer_id == current_user.id,
                        PickupAssignment.status == AssignmentStatus.FAILED,
                    )
                ),
            }
            recent = self.admin.list_activity_logs(actor_user_id=current_user.id, limit=10)

        else:  # ADMIN / OPERATIONS_MANAGER
            metrics = {
                "total_users": self.admin.count_scalar(select(func.count(User.id))),
                "total_organizations": self.admin.org_count(),
                "pending_verifications": self.admin.count_scalar(
                    select(func.count(OrganizationVerification.id)).where(
                        OrganizationVerification.status == VerificationStatus.PENDING
                    )
                ),
                "total_donations": self.admin.count_scalar(select(func.count(FoodDonation.id))),
                "pending_requests": self.admin.count_scalar(
                    select(func.count(DonationRequest.id)).where(
                        DonationRequest.status == DonationRequestStatus.PENDING
                    )
                ),
                "completed_donations": self.admin.count_scalar(
                    select(func.count(FoodDonation.id)).where(
                        FoodDonation.status == DonationStatus.COMPLETED
                    )
                ),
                "total_quantity_redistributed": round(
                    self.admin.sum_decimal(
                        select(func.coalesce(func.sum(DonationRequest.requested_quantity), 0)).where(
                            DonationRequest.status == DonationRequestStatus.COMPLETED
                        )
                    ),
                    2,
                ),
            }
            recent = self.admin.list_activity_logs(limit=12)

        return DashboardSummaryResponse(
            role=role,
            metrics=metrics,
            recent_activity=[_to_activity(log) for log in recent],
        )
