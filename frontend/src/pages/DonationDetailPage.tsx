import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, MapPin } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { Donation } from '../types';

export function DonationDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [donation, setDonation] = useState<Donation | null>(null);
  const [reqQty, setReqQty] = useState('');
  const [reqNotes, setReqNotes] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const load = async () => {
    if (!id) return;
    try {
      const data = await api.getDonation(Number(id));
      setDonation(data);
      setReqQty(String(data.remaining_quantity));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load donation');
    }
  };

  useEffect(() => {
    void load();
  }, [id]);

  const handleRequest = async (e: FormEvent) => {
    e.preventDefault();
    if (!donation) return;
    setError('');
    setSuccess('');
    setSubmitting(true);
    try {
      await api.createRequest({
        donation_id: donation.id,
        requested_quantity: Number(reqQty),
        notes: reqNotes || undefined,
      });
      setSuccess('Request submitted! Track approval status on the Requests page.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit request');
    } finally {
      setSubmitting(false);
    }
  };

  if (!donation) {
    return (
      <div className="mx-auto max-w-3xl">
        {error ? (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {error}
          </div>
        ) : (
          <div className="card h-64 animate-pulse bg-slate-100" />
        )}
      </div>
    );
  }

  const canRequest =
    user?.role === 'NGO' &&
    ['PUBLISHED', 'REQUESTED'].includes(donation.status) &&
    Number(donation.remaining_quantity) > 0;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link to="/donations" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" />
        Back to Donations
      </Link>

      <div className="card space-y-5 p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="font-mono text-xs text-slate-500">{donation.batch_code}</p>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">{donation.title}</h1>
            <p className="text-sm text-slate-600">
              Donated by <span className="font-semibold text-slate-800">{donation.organization_name}</span>
            </p>
          </div>
          <StatusBadge status={donation.status} />
        </div>

        {donation.description && <p className="text-sm text-slate-700">{donation.description}</p>}

        <div className="grid grid-cols-2 gap-4 rounded-xl bg-slate-50 p-4 text-sm sm:grid-cols-4">
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Available</p>
            <p className="mt-1 font-bold text-slate-900">
              {donation.remaining_quantity} / {donation.quantity} {donation.unit}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Category</p>
            <p className="mt-1 font-semibold text-slate-900">{donation.category}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Dietary</p>
            <p className="mt-1 font-semibold text-slate-900">{donation.dietary_type.replaceAll('_', ' ')}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Storage</p>
            <p className="mt-1 font-semibold text-slate-900">{donation.storage_requirement.replaceAll('_', ' ')}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Pickup Location</p>
            <p className="mt-1 flex items-center gap-1.5 text-slate-800">
              <MapPin className="h-4 w-4 text-brand-600" />
              {donation.pickup_address}, {donation.city}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Best Before</p>
            <p className="mt-1 text-slate-800">{new Date(donation.expires_at).toLocaleString()}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Pickup Window</p>
            <p className="mt-1 text-slate-800">
              {new Date(donation.pickup_window_start).toLocaleTimeString()} –{' '}
              {new Date(donation.pickup_window_end).toLocaleTimeString()}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Allergens</p>
            <p className="mt-1 text-slate-800">{donation.allergens || 'None specified — verify on handover'}</p>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {error}
          </div>
        )}
        {success && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            {success}{' '}
            <button onClick={() => navigate('/requests')} className="font-semibold underline">
              Open Requests
            </button>
          </div>
        )}

        {canRequest && (
          <form onSubmit={handleRequest} className="space-y-4 border-t border-slate-200 pt-5">
            <h2 className="text-base font-bold text-slate-900">Request This Donation</h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="label" htmlFor="req-qty">Quantity ({donation.unit})</label>
                <input
                  id="req-qty"
                  type="number"
                  step="0.5"
                  min="0.5"
                  max={Number(donation.remaining_quantity)}
                  required
                  className="input"
                  value={reqQty}
                  onChange={(e) => setReqQty(e.target.value)}
                />
              </div>
              <div className="sm:col-span-2">
                <label className="label" htmlFor="req-notes">Notes for Donor</label>
                <input
                  id="req-notes"
                  className="input"
                  placeholder="e.g., Meal distribution count or pickup timing note"
                  value={reqNotes}
                  onChange={(e) => setReqNotes(e.target.value)}
                />
              </div>
            </div>
            <button type="submit" disabled={submitting} className="btn-primary">
              {submitting ? 'Submitting...' : 'Submit Food Request'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
