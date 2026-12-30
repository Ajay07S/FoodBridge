from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    AssignmentStatus,
    DietaryType,
    DonationRequestStatus,
    DonationStatus,
    StorageRequirement,
)


class DonationCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str | None = None
    category: str = Field(min_length=2, max_length=80)
    quantity: Decimal = Field(gt=0)
    unit: str = Field(default="kg", min_length=1, max_length=32)
    dietary_type: DietaryType = DietaryType.VEGETARIAN
    allergens: str | None = Field(default=None, max_length=255)
    storage_requirement: StorageRequirement = StorageRequirement.AMBIENT
    prepared_at: datetime
    expires_at: datetime
    pickup_window_start: datetime
    pickup_window_end: datetime
    pickup_address: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    publish: bool = True

    @model_validator(mode="after")
    def _validate_windows(self) -> "DonationCreate":
        if self.expires_at <= self.prepared_at:
            raise ValueError("expires_at must be after prepared_at")
        if self.pickup_window_end <= self.pickup_window_start:
            raise ValueError("pickup_window_end must be after pickup_window_start")
        return self


class DonationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    category: str | None = Field(default=None, min_length=2, max_length=80)
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=32)
    dietary_type: DietaryType | None = None
    allergens: str | None = Field(default=None, max_length=255)
    storage_requirement: StorageRequirement | None = None
    expires_at: datetime | None = None
    pickup_window_start: datetime | None = None
    pickup_window_end: datetime | None = None
    pickup_address: str | None = Field(default=None, min_length=3, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=100)


class DonationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donor_id: int
    organization_id: int
    organization_name: str | None = None
    donor_name: str | None = None
    batch_code: str
    title: str
    description: str | None = None
    category: str
    quantity: Decimal
    remaining_quantity: Decimal
    unit: str
    dietary_type: DietaryType
    allergens: str | None = None
    storage_requirement: StorageRequirement
    prepared_at: datetime
    expires_at: datetime
    pickup_window_start: datetime
    pickup_window_end: datetime
    pickup_address: str
    city: str
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    status: DonationStatus
    request_count: int = 0
    created_at: datetime
    updated_at: datetime


class DonationRequestCreate(BaseModel):
    donation_id: int
    requested_quantity: Decimal = Field(gt=0)
    notes: str | None = Field(default=None, max_length=1000)


class RequestDecisionPayload(BaseModel):
    review_notes: str | None = Field(default=None, max_length=1000)


class DonationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donation_id: int
    donation_title: str | None = None
    donation_batch_code: str | None = None
    donation_status: DonationStatus | None = None
    donation_unit: str | None = None
    pickup_address: str | None = None
    pickup_city: str | None = None
    donor_org_name: str | None = None
    ngo_org_id: int
    ngo_org_name: str | None = None
    requested_by_id: int
    requested_by_name: str | None = None
    reviewed_by_id: int | None = None
    requested_quantity: Decimal
    notes: str | None = None
    review_notes: str | None = None
    status: DonationRequestStatus
    assignment_id: int | None = None
    assignment_status: AssignmentStatus | None = None
    volunteer_name: str | None = None
    created_at: datetime
    updated_at: datetime


class AssignVolunteerPayload(BaseModel):
    volunteer_id: int
    scheduled_pickup_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=500)


class AssignmentActionPayload(BaseModel):
    notes: str | None = Field(default=None, max_length=500)
    failure_reason: str | None = Field(default=None, max_length=500)


class PickupAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donation_id: int
    donation_title: str | None = None
    donation_batch_code: str | None = None
    donation_category: str | None = None
    donation_quantity: Decimal | None = None
    donation_unit: str | None = None
    pickup_address: str | None = None
    pickup_city: str | None = None
    pickup_window_start: datetime | None = None
    pickup_window_end: datetime | None = None
    donor_org_name: str | None = None
    request_id: int | None = None
    requested_quantity: Decimal | None = None
    ngo_org_name: str | None = None
    delivery_address: str | None = None
    volunteer_id: int | None = None
    volunteer_name: str | None = None
    status: AssignmentStatus
    scheduled_pickup_at: datetime | None = None
    actual_pickup_at: datetime | None = None
    delivered_at: datetime | None = None
    estimated_distance_km: Decimal | None = None
    failure_reason: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
