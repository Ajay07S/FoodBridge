from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import OrganizationStatus, OrganizationType, RoleName, VerificationStatus


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


class AdminUserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None = None
    role: RoleName
    organization_id: int | None = None
    organization_name: str | None = None
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None = None
    created_at: datetime


class VolunteerOptionResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str | None = None
    vehicle_type: str | None = None
    service_city: str | None = None
    is_available: bool = True
    total_deliveries: int = 0


class AdminVerificationResponse(BaseModel):
    id: int
    organization_id: int
    organization_name: str
    organization_type: OrganizationType
    organization_city: str
    organization_status: OrganizationStatus
    submitted_by_id: int
    submitted_by_name: str
    reviewed_by_id: int | None = None
    status: VerificationStatus
    document_reference: str | None = None
    submission_notes: str | None = None
    review_notes: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None


class ActivityLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None = None
    actor_name: str | None = None
    organization_id: int | None = None
    action: str
    entity_type: str
    entity_id: int | None = None
    details_json: str | None = None
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_type: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    entity_type: str | None = None
    entity_id: int | None = None
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    role: RoleName
    metrics: dict[str, Any]
    recent_activity: list[ActivityLogResponse]
