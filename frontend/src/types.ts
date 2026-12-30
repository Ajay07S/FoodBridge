export type RoleName = 'ADMIN' | 'DONOR' | 'NGO' | 'VOLUNTEER' | 'OPERATIONS_MANAGER';

export type OrganizationType =
  | 'RESTAURANT'
  | 'HOTEL'
  | 'SUPERMARKET'
  | 'CANTEEN'
  | 'BAKERY'
  | 'NGO'
  | 'FOOD_BANK'
  | 'VOLUNTEER_GROUP'
  | 'PLATFORM';

export type OrganizationStatus = 'PENDING' | 'VERIFIED' | 'REJECTED' | 'SUSPENDED';

export type DonationStatus =
  | 'DRAFT'
  | 'PUBLISHED'
  | 'REQUESTED'
  | 'APPROVED'
  | 'ASSIGNED'
  | 'READY_FOR_PICKUP'
  | 'PICKED_UP'
  | 'DELIVERED'
  | 'COMPLETED'
  | 'REJECTED'
  | 'CANCELLED'
  | 'EXPIRED';

export type DonationRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED' | 'COMPLETED';

export type AssignmentStatus =
  | 'OPEN'
  | 'ASSIGNED'
  | 'ACCEPTED'
  | 'REJECTED'
  | 'EN_ROUTE_PICKUP'
  | 'PICKED_UP'
  | 'DELIVERED'
  | 'FAILED'
  | 'CANCELLED';

export type DietaryType = 'VEGETARIAN' | 'VEGAN' | 'NON_VEGETARIAN' | 'MIXED';
export type StorageRequirement = 'AMBIENT' | 'CHILLED' | 'FROZEN' | 'HOT_HOLD';

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: RoleName;
  organization_id: number | null;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Organization {
  id: number;
  name: string;
  organization_type: OrganizationType;
  description: string | null;
  email: string | null;
  phone: string | null;
  address_line: string;
  city: string;
  state: string | null;
  postal_code: string | null;
  country: string;
  status: OrganizationStatus;
  created_at: string;
  updated_at: string;
}

export interface Donation {
  id: number;
  donor_id: number;
  organization_id: number;
  organization_name: string | null;
  donor_name: string | null;
  batch_code: string;
  title: string;
  description: string | null;
  category: string;
  quantity: string | number;
  remaining_quantity: string | number;
  unit: string;
  dietary_type: DietaryType;
  allergens: string | null;
  storage_requirement: StorageRequirement;
  prepared_at: string;
  expires_at: string;
  pickup_window_start: string;
  pickup_window_end: string;
  pickup_address: string;
  city: string;
  status: DonationStatus;
  request_count: number;
  created_at: string;
  updated_at: string;
}

export interface DonationRequestItem {
  id: number;
  donation_id: number;
  donation_title: string | null;
  donation_batch_code: string | null;
  donation_status: DonationStatus | null;
  donation_unit: string | null;
  pickup_address: string | null;
  pickup_city: string | null;
  donor_org_name: string | null;
  ngo_org_id: number;
  ngo_org_name: string | null;
  requested_by_id: number;
  requested_by_name: string | null;
  requested_quantity: string | number;
  notes: string | null;
  review_notes: string | null;
  status: DonationRequestStatus;
  assignment_id: number | null;
  assignment_status: AssignmentStatus | null;
  volunteer_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface PickupAssignment {
  id: number;
  donation_id: number;
  donation_title: string | null;
  donation_batch_code: string | null;
  donation_category: string | null;
  donation_quantity: string | number | null;
  donation_unit: string | null;
  pickup_address: string | null;
  pickup_city: string | null;
  pickup_window_start: string | null;
  pickup_window_end: string | null;
  donor_org_name: string | null;
  request_id: number | null;
  requested_quantity: string | number | null;
  ngo_org_name: string | null;
  delivery_address: string | null;
  volunteer_id: number | null;
  volunteer_name: string | null;
  status: AssignmentStatus;
  scheduled_pickup_at: string | null;
  actual_pickup_at: string | null;
  delivered_at: string | null;
  estimated_distance_km: string | number | null;
  failure_reason: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: RoleName;
  organization_id: number | null;
  organization_name: string | null;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface VolunteerOption {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  vehicle_type: string | null;
  service_city: string | null;
  is_available: boolean;
  total_deliveries: number;
}

export interface AdminVerification {
  id: number;
  organization_id: number;
  organization_name: string;
  organization_type: OrganizationType;
  organization_city: string;
  organization_status: OrganizationStatus;
  submitted_by_id: number;
  submitted_by_name: string;
  status: 'PENDING' | 'APPROVED' | 'REJECTED';
  document_reference: string | null;
  submission_notes: string | null;
  review_notes: string | null;
  submitted_at: string;
  reviewed_at: string | null;
}

export interface ActivityLog {
  id: number;
  actor_user_id: number | null;
  actor_name: string | null;
  organization_id: number | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  details_json: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface DashboardSummary {
  role: RoleName;
  metrics: Record<string, number>;
  recent_activity: ActivityLog[];
}
