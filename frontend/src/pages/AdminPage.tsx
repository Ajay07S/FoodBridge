import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { AdminUser, AdminVerification, Donation, Organization } from '../types';

export function AdminPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [verifications, setVerifications] = useState<AdminVerification[]>([]);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [donations, setDonations] = useState<Donation[]>([]);
  const [tab, setTab] = useState<'verifications' | 'users' | 'orgs' | 'donations'>('verifications');
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [u, v, o, d] = await Promise.all([
        api.adminUsers(),
        api.adminVerifications(),
        api.listOrganizations(),
        api.listDonations(),
      ]);
      setUsers(u);
      setVerifications(v);
      setOrgs(o);
      setDonations(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load admin data');
    }
  }, []);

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
        <h1 className="text-2xl font-bold text-slate-900">Admin Governance Panel</h1>
        <p className="text-sm text-slate-600">
          Review organization verifications, manage user accounts, and monitor donations.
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

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          { id: 'verifications', label: `Verifications (${verifications.length})` },
          { id: 'users', label: `Users (${users.length})` },
          { id: 'orgs', label: `Organizations (${orgs.length})` },
          { id: 'donations', label: `Donations (${donations.length})` },
        ].map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id as typeof tab)}
            className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
              tab === item.id
                ? 'bg-brand-600 text-white'
                : 'bg-white text-slate-700 hover:bg-slate-100'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'verifications' && (
        <div className="space-y-3">
          {verifications.length === 0 ? (
            <div className="card p-8 text-center text-sm text-slate-500">
              No verification requests yet.
            </div>
          ) : (
            verifications.map((v) => (
              <div key={v.id} className="card flex flex-wrap items-center justify-between gap-4 p-5">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-bold text-slate-900">{v.organization_name}</h2>
                    <StatusBadge status={v.status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    {v.organization_type} · {v.organization_city} · Submitted by {v.submitted_by_name}
                  </p>
                  {v.document_reference && (
                    <p className="mt-1 font-mono text-xs text-slate-500">{v.document_reference}</p>
                  )}
                  {v.submission_notes && (
                    <p className="mt-1 text-xs text-slate-500">{v.submission_notes}</p>
                  )}
                </div>
                {v.status === 'PENDING' && (
                  <div className="flex gap-2">
                    <button
                      onClick={() =>
                        void runAction(
                          () => api.reviewVerification(v.id, 'APPROVED', 'Approved by admin'),
                          `${v.organization_name} verified.`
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
                          () => api.reviewVerification(v.id, 'REJECTED', 'Insufficient docs'),
                          `${v.organization_name} rejected.`
                        )
                      }
                      className="btn-danger text-xs"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'users' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Organization</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{u.full_name}</p>
                    <p className="text-xs text-slate-500">{u.email}</p>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-slate-700">
                    {u.role.replaceAll('_', ' ')}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {u.organization_name || '—'}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={u.is_active ? 'ACTIVE' : 'SUSPENDED'} />
                  </td>
                  <td className="px-4 py-3">
                    {user?.role === 'ADMIN' && u.id !== user.id && (
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.adminSetUserStatus(u.id, !u.is_active),
                            `Updated account status for ${u.email}.`
                          )
                        }
                        className={u.is_active ? 'btn-danger text-xs' : 'btn-primary py-1 text-xs'}
                      >
                        {u.is_active ? 'Disable' : 'Activate'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'orgs' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Organization</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">City</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Quick Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {orgs.map((o) => (
                <tr key={o.id}>
                  <td className="px-4 py-3 font-semibold text-slate-900">{o.name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{o.organization_type}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{o.city}</td>
                  <td className="px-4 py-3"><StatusBadge status={o.status} /></td>
                  <td className="px-4 py-3 flex gap-2">
                    {o.status !== 'VERIFIED' && (
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.updateOrganizationStatus(o.id, 'VERIFIED', 'Verified by admin'),
                            `${o.name} marked VERIFIED.`
                          )
                        }
                        className="btn-primary py-1 text-xs"
                      >
                        Verify
                      </button>
                    )}
                    {o.status !== 'SUSPENDED' && (
                      <button
                        onClick={() =>
                          void runAction(
                            () => api.updateOrganizationStatus(o.id, 'SUSPENDED', 'Suspended by admin'),
                            `${o.name} suspended.`
                          )
                        }
                        className="btn-danger text-xs"
                      >
                        Suspend
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'donations' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Donor</th>
                <th className="px-4 py-3">Quantity</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {donations.map((d) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{d.batch_code}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{d.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{d.organization_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-700">
                    {d.remaining_quantity} / {d.quantity} {d.unit}
                  </td>
                  <td className="px-4 py-3"><StatusBadge status={d.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
