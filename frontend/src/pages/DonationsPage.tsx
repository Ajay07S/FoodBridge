import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, PlusCircle, Search } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { Donation } from '../types';

export function DonationsPage() {
  const { user } = useAuth();
  const [donations, setDonations] = useState<Donation[]>([]);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [city, setCity] = useState('');
  const [onlyAvailable, setOnlyAvailable] = useState(user?.role === 'NGO');
  const [mineOnly, setMineOnly] = useState(user?.role === 'DONOR');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');

  const loadDonations = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const list = await api.listDonations({
        search: search || undefined,
        category: category || undefined,
        city: city || undefined,
        only_available: onlyAvailable,
        mine_only: mineOnly,
      });
      setDonations(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load donations');
    } finally {
      setLoading(false);
    }
  }, [search, category, city, onlyAvailable, mineOnly]);

  useEffect(() => {
    void loadDonations();
  }, [loadDonations]);

  const handlePublish = async (id: number) => {
    try {
      await api.publishDonation(id);
      setFeedback('Donation published successfully.');
      void loadDonations();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to publish');
    }
  };

  const handleCancel = async (id: number) => {
    if (!window.confirm('Cancel this donation? Pending requests will be cancelled.')) return;
    try {
      await api.cancelDonation(id);
      setFeedback('Donation cancelled.');
      void loadDonations();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to cancel');
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Food Donations</h1>
          <p className="text-sm text-slate-600">
            Search surplus food listings, check expiry windows, and take action.
          </p>
        </div>
        {(user?.role === 'DONOR' || user?.role === 'ADMIN') && (
          <Link to="/donations/new" className="btn-primary">
            <PlusCircle className="h-4 w-4" />
            New Donation
          </Link>
        )}
      </div>

      {/* Filters */}
      <div className="card grid grid-cols-1 gap-3 p-4 md:grid-cols-5">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search food name, category, batch code..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All Categories</option>
          <option value="Prepared Meals">Prepared Meals</option>
          <option value="Bakery">Bakery</option>
          <option value="Produce">Produce</option>
          <option value="Dairy">Dairy</option>
          <option value="Packaged">Packaged</option>
        </select>
        <input
          className="input"
          placeholder="Filter by city"
          value={city}
          onChange={(e) => setCity(e.target.value)}
        />
        <div className="flex items-center gap-3 text-xs font-medium text-slate-700">
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={onlyAvailable}
              onChange={(e) => {
                setOnlyAvailable(e.target.checked);
                if (e.target.checked) setMineOnly(false);
              }}
            />
            Available
          </label>
          {user?.role === 'DONOR' && (
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={mineOnly}
                onChange={(e) => {
                  setMineOnly(e.target.checked);
                  if (e.target.checked) setOnlyAvailable(false);
                }}
              />
              Mine
            </label>
          )}
        </div>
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
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="card h-52 animate-pulse bg-slate-100" />
          ))}
        </div>
      ) : donations.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">
          No donations match the current filters.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {donations.map((d) => {
            const isOwner = user?.organization_id === d.organization_id || user?.role === 'ADMIN';
            return (
              <div key={d.id} className="card flex flex-col justify-between p-5">
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-mono text-slate-500">{d.batch_code}</span>
                    <StatusBadge status={d.status} />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-slate-900">{d.title}</h2>
                    <p className="text-xs text-slate-500">{d.organization_name || 'Donor Org'}</p>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                      {d.category}
                    </span>
                    <span className="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                      {d.remaining_quantity} / {d.quantity} {d.unit}
                    </span>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-600">
                      {d.storage_requirement.replaceAll('_', ' ')}
                    </span>
                  </div>
                  <p className="flex items-center gap-1.5 text-xs text-slate-600">
                    <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    {d.pickup_address}, {d.city}
                  </p>
                  <p className="text-xs text-slate-500">
                    Expires: <span className="font-medium text-slate-700">{new Date(d.expires_at).toLocaleString()}</span>
                  </p>
                </div>

                <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                  <Link to={`/donations/${d.id}`} className="btn-primary flex-1 py-1.5 text-xs">
                    {user?.role === 'NGO' ? 'View & Request' : 'View Details'}
                  </Link>
                  {isOwner && d.status === 'DRAFT' && (
                    <button onClick={() => void handlePublish(d.id)} className="btn-secondary py-1.5 text-xs">
                      Publish
                    </button>
                  )}
                  {isOwner && ['DRAFT', 'PUBLISHED', 'REQUESTED'].includes(d.status) && (
                    <button onClick={() => void handleCancel(d.id)} className="btn-danger text-xs">
                      Cancel
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
