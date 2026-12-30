import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ClipboardList, Package, PlusCircle, ShieldCheck, Truck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { DashboardSummary } from '../types';

function formatLabel(key: string): string {
  return key
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api
      .dashboardSummary()
      .then((data) => {
        if (active) setSummary(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load dashboard');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!user) return null;

  const metricEntries = summary ? Object.entries(summary.metrics) : [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Welcome back, {user.full_name}
          </h1>
          <p className="text-sm text-slate-600">
            Live {user.role.replaceAll('_', ' ')} metrics computed directly from the FoodLoop database.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(user.role === 'DONOR' || user.role === 'ADMIN') && (
            <Link to="/donations/new" className="btn-primary">
              <PlusCircle className="h-4 w-4" />
              Create Donation
            </Link>
          )}
          {user.role === 'NGO' && (
            <Link to="/donations" className="btn-primary">
              <Package className="h-4 w-4" />
              Browse Food
            </Link>
          )}
          {user.role === 'VOLUNTEER' && (
            <Link to="/pickups" className="btn-primary">
              <Truck className="h-4 w-4" />
              View Pickups
            </Link>
          )}
          {(user.role === 'ADMIN' || user.role === 'OPERATIONS_MANAGER') && (
            <Link to="/admin" className="btn-primary">
              <ShieldCheck className="h-4 w-4" />
              Manage Platform
            </Link>
          )}
        </div>
      </div>

      {(user.role === 'DONOR' || user.role === 'NGO') && !user.organization_id && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>
              Your account is not linked to an organization yet. Create your organization profile to{' '}
              {user.role === 'DONOR' ? 'publish donations' : 'request available donations'}.
            </span>
            <Link to="/organizations" className="btn-primary py-1.5 text-xs">
              Set Up Organization
            </Link>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="card h-28 animate-pulse bg-slate-100" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {metricEntries.map(([key, value]) => (
            <div key={key} className="card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {formatLabel(key)}
              </p>
              <p className="mt-2 text-3xl font-bold text-slate-900">
                {key.includes('quantity') ? `${value} kg` : value}
              </p>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Recent Database Activity</h2>
            <span className="text-xs text-slate-500">Latest audit events</span>
          </div>
          {!summary || summary.recent_activity.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No activity recorded yet. Start by creating a donation or processing a request.
            </p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {summary.recent_activity.map((log) => (
                <li key={log.id} className="flex items-center justify-between gap-4 py-3 text-sm">
                  <div>
                    <p className="font-semibold text-slate-900">
                      {log.action.replaceAll('_', ' ')}
                    </p>
                    <p className="text-xs text-slate-500">
                      {log.actor_name || 'System'} · {log.entity_type}
                      {log.entity_id ? ` #${log.entity_id}` : ''}
                    </p>
                  </div>
                  <span className="shrink-0 text-xs text-slate-400">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card p-5">
          <h2 className="mb-4 text-base font-bold text-slate-900">Quick Navigation</h2>
          <div className="space-y-2">
            <Link
              to="/donations"
              className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm font-medium text-slate-800 hover:border-brand-500 hover:bg-brand-50"
            >
              <span className="flex items-center gap-2">
                <Package className="h-4 w-4 text-brand-600" />
                Browse Donations
              </span>
              <ArrowRight className="h-4 w-4 text-slate-400" />
            </Link>
            {user.role !== 'VOLUNTEER' && (
              <Link
                to="/requests"
                className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm font-medium text-slate-800 hover:border-brand-500 hover:bg-brand-50"
              >
                <span className="flex items-center gap-2">
                  <ClipboardList className="h-4 w-4 text-brand-600" />
                  Request Management
                </span>
                <ArrowRight className="h-4 w-4 text-slate-400" />
              </Link>
            )}
            <Link
              to="/pickups"
              className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm font-medium text-slate-800 hover:border-brand-500 hover:bg-brand-50"
            >
              <span className="flex items-center gap-2">
                <Truck className="h-4 w-4 text-brand-600" />
                Pickup &amp; Delivery Tracking
              </span>
              <ArrowRight className="h-4 w-4 text-slate-400" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
