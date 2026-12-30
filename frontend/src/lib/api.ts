import type {
  AdminUser,
  AdminVerification,
  DashboardSummary,
  Donation,
  DonationRequestItem,
  NotificationItem,
  Organization,
  PickupAssignment,
  TokenResponse,
  User,
  VolunteerOption,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || '/api/v1';

const ACCESS_KEY = 'foodloop_access_token';
const REFRESH_KEY = 'foodloop_refresh_token';

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((err: { loc?: string[]; msg?: string }) => {
          const field = err.loc ? err.loc[err.loc.length - 1] : '';
          return field ? `${field}: ${err.msg}` : err.msg;
        })
        .join(', ');
    }
  } catch {
    // ignore json parse error
  }
  return `Request failed (${response.status})`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const message = await parseError(response);
    throw new ApiError(response.status, message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
    role: 'DONOR' | 'NGO' | 'VOLUNTEER';
  }) =>
    request<TokenResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  logout: () =>
    request<{ message: string }>('/auth/logout', {
      method: 'POST',
      body: JSON.stringify({ refresh_token: getRefreshToken() }),
    }),
  me: () => request<User>('/auth/me'),

  // Dashboard & Notifications
  dashboardSummary: () => request<DashboardSummary>('/dashboard/summary'),
  notifications: () => request<NotificationItem[]>('/notifications'),
  markNotificationRead: (id: number) =>
    request<NotificationItem>(`/notifications/${id}/read`, { method: 'PATCH' }),

  // Organizations
  listOrganizations: (params?: { status?: string; city?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.city) qs.set('city', params.city);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Organization[]>(`/organizations${suffix}`);
  },
  createOrganization: (payload: {
    name: string;
    organization_type: string;
    address_line: string;
    city: string;
    phone?: string;
    description?: string;
  }) =>
    request<Organization>('/organizations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitVerification: (orgId: number, payload: { document_reference?: string; submission_notes?: string }) =>
    request<AdminVerification>(`/organizations/${orgId}/verifications`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reviewVerification: (verificationId: number, status: 'APPROVED' | 'REJECTED', review_notes?: string) =>
    request<AdminVerification>(`/organizations/verifications/${verificationId}/review`, {
      method: 'PATCH',
      body: JSON.stringify({ status, review_notes }),
    }),
  updateOrganizationStatus: (orgId: number, status: string, reason?: string) =>
    request<Organization>(`/organizations/${orgId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, reason }),
    }),

  // Donations
  listDonations: (params?: {
    search?: string;
    category?: string;
    city?: string;
    status?: string;
    mine_only?: boolean;
    only_available?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.category) qs.set('category', params.category);
    if (params?.city) qs.set('city', params.city);
    if (params?.status) qs.set('status', params.status);
    if (params?.mine_only) qs.set('mine_only', 'true');
    if (params?.only_available) qs.set('only_available', 'true');
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Donation[]>(`/donations${suffix}`);
  },
  getDonation: (id: number) => request<Donation>(`/donations/${id}`),
  createDonation: (payload: Record<string, unknown>) =>
    request<Donation>('/donations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  publishDonation: (id: number) =>
    request<Donation>(`/donations/${id}/publish`, { method: 'POST' }),
  cancelDonation: (id: number) =>
    request<Donation>(`/donations/${id}/cancel`, { method: 'POST' }),

  // Requests
  listRequests: (status?: string) =>
    request<DonationRequestItem[]>(`/requests${status ? `?status=${status}` : ''}`),
  createRequest: (payload: { donation_id: number; requested_quantity: number; notes?: string }) =>
    request<DonationRequestItem>('/requests', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  approveRequest: (id: number, review_notes?: string) =>
    request<DonationRequestItem>(`/requests/${id}/approve`, {
      method: 'PATCH',
      body: JSON.stringify({ review_notes }),
    }),
  rejectRequest: (id: number, review_notes?: string) =>
    request<DonationRequestItem>(`/requests/${id}/reject`, {
      method: 'PATCH',
      body: JSON.stringify({ review_notes }),
    }),
  confirmReceipt: (id: number, review_notes?: string) =>
    request<DonationRequestItem>(`/requests/${id}/confirm-receipt`, {
      method: 'PATCH',
      body: JSON.stringify({ review_notes }),
    }),

  // Assignments
  listAssignments: (status?: string) =>
    request<PickupAssignment[]>(`/assignments${status ? `?status=${status}` : ''}`),
  listAvailableAssignments: () => request<PickupAssignment[]>('/assignments/available'),
  listVolunteers: () => request<VolunteerOption[]>('/admin/volunteers'),
  assignVolunteer: (assignmentId: number, volunteer_id: number, notes?: string) =>
    request<PickupAssignment>(`/assignments/${assignmentId}/assign`, {
      method: 'POST',
      body: JSON.stringify({ volunteer_id, notes }),
    }),
  acceptAssignment: (assignmentId: number) =>
    request<PickupAssignment>(`/assignments/${assignmentId}/accept`, { method: 'POST' }),
  confirmPickup: (assignmentId: number, notes?: string) =>
    request<PickupAssignment>(`/assignments/${assignmentId}/pickup`, {
      method: 'PATCH',
      body: JSON.stringify({ notes }),
    }),
  confirmDelivery: (assignmentId: number, notes?: string) =>
    request<PickupAssignment>(`/assignments/${assignmentId}/deliver`, {
      method: 'PATCH',
      body: JSON.stringify({ notes }),
    }),
  failAssignment: (assignmentId: number, failure_reason: string) =>
    request<PickupAssignment>(`/assignments/${assignmentId}/fail`, {
      method: 'PATCH',
      body: JSON.stringify({ failure_reason }),
    }),

  // Admin
  adminUsers: () => request<AdminUser[]>('/admin/users'),
  adminSetUserStatus: (userId: number, is_active: boolean) =>
    request<AdminUser>(`/admin/users/${userId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active }),
    }),
  adminVerifications: () => request<AdminVerification[]>('/admin/verifications'),
};
