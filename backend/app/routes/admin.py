from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_roles
from app.database.session import get_db
from app.models.enums import RoleName
from app.models.identity import User
from app.schemas.admin import (
    ActivityLogResponse,
    AdminUserResponse,
    AdminUserStatusUpdate,
    AdminVerificationResponse,
    DashboardSummaryResponse,
    NotificationResponse,
    VolunteerOptionResponse,
)
from app.services.admin_service import AdminService

router = APIRouter(tags=["Dashboard, Notifications & Admin"])


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummaryResponse,
    summary="Role-specific live database dashboard metrics",
)
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    return AdminService(db).get_dashboard_summary(current_user)


@router.get(
    "/notifications",
    response_model=list[NotificationResponse],
    summary="List notifications for the authenticated user",
)
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    return AdminService(db).list_notifications(current_user)


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a notification as read",
)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return AdminService(db).mark_notification_read(notification_id, current_user=current_user)


@router.get(
    "/admin/users",
    response_model=list[AdminUserResponse],
    summary="List all platform users (Admin / Operations Manager)",
)
def admin_list_users(
    _: User = Depends(require_roles(RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)),
    db: Session = Depends(get_db),
) -> list[AdminUserResponse]:
    return AdminService(db).list_users()


@router.patch(
    "/admin/users/{user_id}/status",
    response_model=AdminUserResponse,
    summary="Enable or disable a user account (Admin only)",
)
def admin_set_user_status(
    user_id: int,
    payload: AdminUserStatusUpdate,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    return AdminService(db).set_user_status(user_id, is_active=payload.is_active, actor=admin)


@router.get(
    "/admin/volunteers",
    response_model=list[VolunteerOptionResponse],
    summary="List active volunteers available for pickup assignment",
)
def list_volunteers(
    _: User = Depends(
        require_roles(RoleName.DONOR, RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> list[VolunteerOptionResponse]:
    return AdminService(db).list_volunteers()


@router.get(
    "/admin/verifications",
    response_model=list[AdminVerificationResponse],
    summary="List all organization verification requests (Admin / Operations Manager)",
)
def admin_list_verifications(
    _: User = Depends(require_roles(RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)),
    db: Session = Depends(get_db),
) -> list[AdminVerificationResponse]:
    return AdminService(db).list_verifications()


@router.get(
    "/admin/activity-logs",
    response_model=list[ActivityLogResponse],
    summary="List platform audit/activity logs (Admin / Operations Manager)",
)
def admin_list_activity_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_roles(RoleName.ADMIN, RoleName.OPERATIONS_MANAGER)),
    db: Session = Depends(get_db),
) -> list[ActivityLogResponse]:
    return AdminService(db).list_activity_logs(limit=limit)
