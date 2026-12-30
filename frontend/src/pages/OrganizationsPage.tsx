import { useEffect, useState, type FormEvent } from 'react';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { Organization } from '../types';

export function OrganizationsPage() {
  const { user, refreshUser } = useAuth();
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [name, setName] = useState('');
  const [orgType, setOrgType] = useState(user?.role === 'NGO' ? 'NGO' : 'RESTAURANT');
  const [address, setAddress] = useState('');
  const [city, setCity] = useState('Bengaluru');
  const [phone, setPhone] = useState('');
  const [docRef, setDocRef] = useState('');
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');

  const load = async () => {
    try {
      setOrgs(await api.listOrganizations());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load organizations');
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setFeedback('');
    try {
      await api.createOrganization({
        name,
        organization_type: orgType,
        address_line: address,
        city,
        phone: phone || undefined,
      });
      await refreshUser();
      await load();
      setFeedback('Organization created and linked to your account.');
      setName('');
      setAddress('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create organization');
    }
  };

  const handleSubmitVerification = async (orgId: number) => {
    setError('');
    setFeedback('');
    try {
      await api.submitVerification(orgId, {
        document_reference: docRef || 'doc://org-registration.pdf',
        submission_notes: 'Submitted via FoodLoop dashboard',
      });
      setFeedback('Verification request submitted for admin review.');
      setDocRef('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit verification');
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Organizations</h1>
        <p className="text-sm text-slate-600">
          Verified FoodLoop partner organizations and onboarding controls.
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

      {user && !user.organization_id && (user.role === 'DONOR' || user.role === 'NGO') && (
        <form onSubmit={handleCreate} className="card space-y-4 p-6">
          <h2 className="text-base font-bold text-slate-900">Register Your Organization</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="org-name">Organization Name</label>
              <input id="org-name" required className="input" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="org-type">Type</label>
              <select id="org-type" className="input" value={orgType} onChange={(e) => setOrgType(e.target.value)}>
                <option value="RESTAURANT">Restaurant</option>
                <option value="HOTEL">Hotel</option>
                <option value="SUPERMARKET">Supermarket</option>
                <option value="BAKERY">Bakery</option>
                <option value="CANTEEN">College Canteen</option>
                <option value="NGO">NGO</option>
                <option value="FOOD_BANK">Food Bank</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="org-addr">Address</label>
              <input id="org-addr" required className="input" value={address} onChange={(e) => setAddress(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="org-city">City</label>
              <input id="org-city" required className="input" value={city} onChange={(e) => setCity(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="org-phone">Phone</label>
              <input id="org-phone" className="input" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
          </div>
          <button type="submit" className="btn-primary">Create Organization</button>
        </form>
      )}

      {user?.organization_id && (user.role === 'DONOR' || user.role === 'NGO') && (
        <div className="card flex flex-wrap items-end gap-3 p-5">
          <div className="flex-1">
            <label className="label" htmlFor="doc-ref">Request Organization Verification</label>
            <input
              id="doc-ref"
              className="input"
              placeholder="Document reference (e.g., FSSAI / NGO Trust Deed ID)"
              value={docRef}
              onChange={(e) => setDocRef(e.target.value)}
            />
          </div>
          <button
            onClick={() => void handleSubmitVerification(user.organization_id!)}
            className="btn-primary"
          >
            Submit Verification
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {orgs.map((o) => (
          <div key={o.id} className="card space-y-2 p-5">
            <div className="flex items-start justify-between">
              <h3 className="font-bold text-slate-900">{o.name}</h3>
              <StatusBadge status={o.status} />
            </div>
            <p className="text-xs font-semibold uppercase text-slate-500">{o.organization_type}</p>
            <p className="text-sm text-slate-600">{o.address_line}, {o.city}</p>
            {o.phone && <p className="text-xs text-slate-500">{o.phone}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
