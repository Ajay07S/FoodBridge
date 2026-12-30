import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, MapPin, Truck } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { PickupAssignment, VolunteerOption } from '../types';

export function PickupsPage() {
  const { user } = useAuth();
  const [assignments, setAssignments] = useState<PickupAssignment[]>([]);
  const [available, setAvailable] = useState<PickupAssignment[]>([]);
  const [volunteers, setVolunteers] = useState<VolunteerOption[]>([]);
  const [selectedVol, setSelectedVol] = useState<Record<number, number>>({});
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);

  const isVolunteer = user?.role === 'VOLUNTEER';
  const canAssign = user?.role === 'DONOR' || user?.role === 'ADMIN' || user?.role === 'OPERATIONS_MANAGER';

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [mine, openList, vols] = await Promise.all([
        api.listAssignments(),
        isVolunteer ? api.listAvailableAssignments() : Promise.resolve([]),
        canAssign ? api.listVolunteers() : Promise.resolve([]),
      ]);
      setAssignments(mine);
      setAvailable(openList);
      setVolunteers(vols);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load pickups');
    } finally {
      setLoading(false);
    }
  }, [isVolunteer, canAssign]);

  useEffect(() => {
    void load();
  }, [load]);

  const runAction = async (fn: () => Promise<unknown>, message: string) => {
    setError('');
    setFeedback('');
    try {
      await fn();
      setFeedback(message);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Pickups &amp; Delivery Tracking</h1>
        <p className="text-sm text-slate-600">
          {isVolunteer
            ? 'Accept open pickups, confirm food collection, and update delivery status.'
            : 'Track active pickups, assign volunteers, and monitor handover progress.'}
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

      {isVolunteer && available.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-slate-900">Open Pickup Tasks Available</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {available.map((task) => (
              <div key={task.id} className="card space-y-3 border-emerald-200 bg-emerald-50/40 p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-bold text-slate-900">{task.donation_title}</h3>
                    <p className="text-xs text-slate-600">
                      Pickup #{task.id} · {task.requested_quantity || task.donation_quantity}{' '}
                      {task.donation_unit}
                    </p>
                  </div>
                  <StatusBadge status={task.status} />
                </div>
                <p className="flex items-center gap-1.5 text-xs text-slate-700">
                  <MapPin className="h-3.5 w-3.5 text-brand-600" />
                  From: {task.donor_org_name} ({task.pickup_address}, {task.pickup_city})
                </p>
                {task.ngo_org_name && (
                  <p className="flex items-center gap-1.5 text-xs text-slate-700">
                    <Truck className="h-3.5 w-3.5 text-sky-600" />
                    To: {task.ngo_org_name} ({task.delivery_address})
                  </p>
                )}
                <button
                  onClick={() =>
                    void runAction(
                      () => api.acceptAssignment(task.id),
                      `Accepted pickup #${task.id}.`
                    )
                  }
                  className="btn-primary w-full py-1.5 text-xs"
                >
                  Accept Pickup Task
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-3">
        <h2 className="text-lg font-bold text-slate-900">
          {isVolunteer ? 'My Assigned Pickups' : 'Pickup Assignments'}
        </h2>
        {loading ? (
          <div className="card h-48 animate-pulse bg-slate-100" />
        ) : assignments.length === 0 ? (
          <div className="card p-10 text-center text-sm text-slate-500">
            No pickup assignments yet.
          </div>
        ) : (
          <div className="space-y-4">
            {assignments.map((a) => (
              <div key={a.id} className="card space-y-3 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold text-slate-900">
                        {a.donation_title || `Donation #${a.donation_id}`}
                      </h3>
                      <StatusBadge status={a.status} />
                    </div>
                    <p className="text-xs text-slate-600">
                      Pickup #{a.id} · Qty: {a.requested_quantity || a.donation_quantity}{' '}
                      {a.donation_unit} · Volunteer:{' '}
                      <span className="font-semibold text-slate-800">
                        {a.volunteer_name || 'Unassigned'}
                      </span>
                    </p>
                    <p className="text-xs text-slate-600">
                      From: {a.donor_org_name} ({a.pickup_address}, {a.pickup_city})
                    </p>
                    {a.ngo_org_name && (
                      <p className="text-xs text-slate-600">
                        To: {a.ngo_org_name} ({a.delivery_address})
                      </p>
                    )}
                    {a.actual_pickup_at && (
                      <p className="text-xs text-sky-700">
                        Picked up: {new Date(a.actual_pickup_at).toLocaleString()}
                      </p>
                    )}
                    {a.delivered_at && (
                      <p className="text-xs text-emerald-700">
                        Delivered: {new Date(a.delivered_at).toLocaleString()}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {canAssign && a.status === 'OPEN' && (
                      <div className="flex items-center gap-2">
                        <select
                          className="input w-48 py-1.5 text-xs"
                          value={selectedVol[a.id] || ''}
                          onChange={(e) =>
                            setSelectedVol((prev) => ({
                              ...prev,
                              [a.id]: Number(e.target.value),
                            }))
                          }
                        >
                          <option value="">Select volunteer...</option>
                          {volunteers.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.full_name}
                            </option>
                          ))}
                        </select>
                        <button
                          disabled={!selectedVol[a.id]}
                          onClick={() =>
                            void runAction(
                              () => api.assignVolunteer(a.id, selectedVol[a.id]),
                              `Volunteer assigned to pickup #${a.id}.`
                            )
                          }
                          className="btn-primary py-1.5 text-xs"
                        >
                          Assign
                        </button>
                      </div>
                    )}

                    {(isVolunteer || user?.role === 'ADMIN' || user?.role === 'OPERATIONS_MANAGER') &&
                      ['ASSIGNED', 'ACCEPTED'].includes(a.status) && (
                        <>
                          <button
                            onClick={() =>
                              void runAction(
                                () => api.confirmPickup(a.id, 'Food collected from donor'),
                                `Pickup #${a.id} marked PICKED UP.`
                              )
                            }
                            className="btn-primary py-1.5 text-xs"
                          >
                            Confirm Pickup
                          </button>
                          <button
                            onClick={() =>
                              void runAction(
                                () => api.failAssignment(a.id, 'Donor unavailable at pickup window'),
                                `Pickup #${a.id} flagged FAILED.`
                              )
                            }
                            className="btn-danger text-xs"
                          >
                            Report Failed
                          </button>
                        </>
                      )}

                    {(isVolunteer || user?.role === 'ADMIN' || user?.role === 'OPERATIONS_MANAGER') &&
                      a.status === 'PICKED_UP' && (
                        <button
                          onClick={() =>
                            void runAction(
                              () => api.confirmDelivery(a.id, 'Delivered to NGO receiving desk'),
                              `Pickup #${a.id} marked DELIVERED. Waiting for NGO receipt confirmation.`
                            )
                          }
                          className="btn-primary py-1.5 text-xs"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Confirm Delivery
                        </button>
                      )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
