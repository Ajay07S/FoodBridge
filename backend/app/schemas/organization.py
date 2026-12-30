from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    OrganizationStatus,
    OrganizationType,
    VehicleType,
    VerificationStatus,
)
from app.schemas.auth import validate_email_format


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    organization_type: OrganizationType
    description: str | None = None
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    address_line: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=30)
    country: str = Field(default="India", max_length=80)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_email_format(value)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    address_line: str | None = Field(default=None, min_length=3, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, max_length=80)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_email_format(value)


class OrganizationStatusUpdate(BaseModel):
    status: OrganizationStatus
    reason: str | None = Field(default=None, max_length=500)


class DonorProfileUpsert(BaseModel):
    business_license_number: str | None = Field(default=None, max_length=120)
    cuisine_types: str | None = Field(default=None, max_length=255)
    default_pickup_instructions: str | None = None
    average_daily_surplus_kg: Decimal | None = Field(default=None, ge=0)
    contact_person: str | None = Field(default=None, max_length=150)


class DonorProfileResponse(DonorProfileUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    created_at: datetime
    updated_at: datetime


class NGOProfileUpsert(BaseModel):
    registration_number: str | None = Field(default=None, max_length=120)
    storage_capacity_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    has_cold_storage: bool = False
    has_transport_vehicle: bool = False
    accepted_food_categories: str | None = Field(default=None, max_length=255)
    serving_capacity_meals: int = Field(default=0, ge=0)
    service_radius_km: Decimal = Field(default=Decimal("10.00"), ge=0)
    operating_hours: str | None = Field(default=None, max_length=160)


class NGOProfileResponse(NGOProfileUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    fulfillment_score: Decimal
    created_at: datetime
    updated_at: datetime


class VolunteerProfileUpsert(BaseModel):
    vehicle_type: VehicleType = VehicleType.NONE
    vehicle_plate: str | None = Field(default=None, max_length=40)
    max_load_kg: Decimal = Field(default=Decimal("10.00"), ge=0)
    service_city: str | None = Field(default=None, max_length=100)
    service_radius_km: Decimal = Field(default=Decimal("10.00"), ge=0)
    is_available: bool = True


class VolunteerProfileResponse(VolunteerProfileUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    total_deliveries: int
    created_at: datetime
    updated_at: datetime


class OrganizationVerificationCreate(BaseModel):
    document_reference: str | None = Field(default=None, max_length=255)
    submission_notes: str | None = Field(default=None, max_length=1000)


class OrganizationVerificationReview(BaseModel):
    status: VerificationStatus
    review_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("status")
    @classmethod
    def _must_be_decision(cls, value: VerificationStatus) -> VerificationStatus:
        if value not in {VerificationStatus.APPROVED, VerificationStatus.REJECTED}:
            raise ValueError("Review status must be APPROVED or REJECTED")
        return value


class OrganizationVerificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    submitted_by_id: int
    reviewed_by_id: int | None = None
    status: VerificationStatus
    document_reference: str | None = None
    submission_notes: str | None = None
    review_notes: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    organization_type: OrganizationType
    description: str | None = None
    email: str | None = None
    phone: str | None = None
    address_line: str
    city: str
    state: str | None = None
    postal_code: str | None = None
    country: str
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    status: OrganizationStatus
    created_at: datetime
    updated_at: datetime
    donor_profile: DonorProfileResponse | None = None
    ngo_profile: NGOProfileResponse | None = None
