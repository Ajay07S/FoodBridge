import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { DonationRequestItem, VolunteerOption } from '../types';

export function RequestsPage() {
  const { user } = useAuth();
  const [requests, setRequests] = useState<DonationRequestItem[]>([]);
  const [volunteers, setVolunteers] = useState<VolunteerOption[]>([]);
  const [selectedVolunteer, setSelectedVolunteer] = useState<Record<number, number>>({});
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);

  const canAssign = user?.role === 'DONOR' || user?.role === 'ADMIN' || user?.role === 'OPERATIONS_MANAGER';

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [reqs, vols] = await Promise.all([
        api.listRequests(),
        canAssign ? api.listVolunteers() : Promise.resolve([]),
      ]);
      setRequests(reqs);
      setVolunteers(vols);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load requests');
    } finally {
      setLoading(false);
    }
  }, [canAssign]);

  useEffect(() => {
    void load();
  }, [load]);

  const runAction = async (fn: () => Promise<unknown>, successMsg: string) => {
    setError('');
    setFeedback('');
    try {
      await fn();
      setFeedback(successMsg);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Donation Requests</h1>
        <p className="text-sm text-slate-600">
          {user?.role === 'DONOR'
            ? 'Review incoming NGO requests, approve or reject, and assign a volunteer.'
            : user?.role === 'NGO'
            ? 'Track your requested food donations and confirm receipt after delivery.'
            : 'Monitor and manage all NGO donation requests.'}
        </p>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="card h-48 animate-pulse bg-slate-100" />
      ) : requests.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">
          No donation requests found.
        </div>
      ) : (
        <div className="space-y-4">
          {requests.map((req) => (
            <div key={req.id} className="card space-y-3 p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-bold text-slate-900">
                      {req.donation_title || `Donation #${req.donation_id}`}
                    </h2>
                    <StatusBadge status={req.status} />
                    {req.assignment_status && <StatusBadge status={req.assignment_status} />}
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Request #{req.id} · Requested:{' '}
                    <span className="font-semibold text-slate-900">
                      {req.requested_quantity} {req.donation_unit}
                    </span>{' '}
                    · NGO: <span className="font-semibold">{req.ngo_org_name || `#${req.ngo_org_id}`}</span>
                    {req.donor_org_name ? ` · Donor: ${req.donor_org_name}` : ''}
                  </p>
                  {req.notes && <p className="mt-1 text-xs text-slate-500">Note: {req.notes}</p>}
                  {req.volunteer_name && (
                    <p className="mt-1 text-xs text-sky-700">
                      Assigned Volunteer: <span className="font-semibold">{req.volunteer_name}</span>
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {canAssign && req.status === 'PENDING' && (
                    <>
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.approveRequest(req.id, 'Approved via dashboard'),
                            `Request #${req.id} approved and pickup assignment opened.`
                          )
                        }
                        className="btn-primary py-1.5 text-xs"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.rejectRequest(req.id, 'Rejected via dashboard'),
                            `Request #${req.id} rejected.`
                          )
                        }
                        className="btn-danger text-xs"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </>
                  )}

                  {canAssign &&
                    req.status === 'APPROVED' &&
                    req.assignment_id &&
                    req.assignment_status === 'OPEN' && (
                      <div className="flex items-center gap-2">
                        <select
                          className="input w-48 py-1.5 text-xs"
                          value={selectedVolunteer[req.id] || ''}
                          onChange={(e) =>
                            setSelectedVolunteer((prev) => ({
                              ...prev,
                              [req.id]: Number(e.target.value),
                            }))
                          }
                        >
                          <option value="">Select volunteer...</option>
                          {volunteers.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.full_name} ({v.vehicle_type || 'N/A'})
                            </option>
                          ))}
                        </select>
                        <button
                          disabled={!selectedVolunteer[req.id]}
                          onClick={() =>
                            void runAction(
                              () =>
                                api.assignVolunteer(
                                  req.assignment_id!,
                                  selectedVolunteer[req.id],
                                  'Assigned from requests panel'
                                ),
                              `Volunteer assigned to pickup #${req.assignment_id}.`
                            )
                          }
                          className="btn-primary py-1.5 text-xs"
                        >
                          Assign
                        </button>
                      </div>
                    )}

                  {(user?.role === 'NGO' || user?.role === 'ADMIN') &&
                    req.status === 'APPROVED' &&
                    req.assignment_status === 'DELIVERED' && (
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.confirmReceipt(req.id, 'Food received in good condition'),
                            `Receipt confirmed! Donation marked COMPLETED.`
                          )
                        }
                        className="btn-primary py-1.5 text-xs"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Confirm Receipt
                      </button>
                    )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
