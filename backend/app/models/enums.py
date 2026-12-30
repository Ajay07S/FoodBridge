import enum


class RoleName(str, enum.Enum):
    ADMIN = "ADMIN"
    DONOR = "DONOR"
    NGO = "NGO"
    VOLUNTEER = "VOLUNTEER"
    OPERATIONS_MANAGER = "OPERATIONS_MANAGER"


class OrganizationType(str, enum.Enum):
    RESTAURANT = "RESTAURANT"
    HOTEL = "HOTEL"
    SUPERMARKET = "SUPERMARKET"
    CANTEEN = "CANTEEN"
    BAKERY = "BAKERY"
    NGO = "NGO"
    FOOD_BANK = "FOOD_BANK"
    VOLUNTEER_GROUP = "VOLUNTEER_GROUP"
    PLATFORM = "PLATFORM"


class OrganizationStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class VerificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class VehicleType(str, enum.Enum):
    NONE = "NONE"
    BICYCLE = "BICYCLE"
    MOTORBIKE = "MOTORBIKE"
    CAR = "CAR"
    VAN = "VAN"
    REFRIGERATED_VAN = "REFRIGERATED_VAN"


class StorageRequirement(str, enum.Enum):
    AMBIENT = "AMBIENT"
    CHILLED = "CHILLED"
    FROZEN = "FROZEN"
    HOT_HOLD = "HOT_HOLD"


class DietaryType(str, enum.Enum):
    VEGETARIAN = "VEGETARIAN"
    VEGAN = "VEGAN"
    NON_VEGETARIAN = "NON_VEGETARIAN"
    MIXED = "MIXED"


class DonationStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    REQUESTED = "REQUESTED"
    APPROVED = "APPROVED"
    ASSIGNED = "ASSIGNED"
    READY_FOR_PICKUP = "READY_FOR_PICKUP"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class DonationRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class AssignmentStatus(str, enum.Enum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    EN_ROUTE_PICKUP = "EN_ROUTE_PICKUP"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class SafetyRiskLevel(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    UNSAFE = "UNSAFE"


class DisputeStatus(str, enum.Enum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"
