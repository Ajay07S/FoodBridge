import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';

function toLocalInput(offsetHours: number): string {
  const dt = new Date(Date.now() + offsetHours * 3600 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function CreateDonationPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('Prepared Meals');
  const [quantity, setQuantity] = useState('15');
  const [unit, setUnit] = useState('kg');
  const [dietaryType, setDietaryType] = useState('VEGETARIAN');
  const [storage, setStorage] = useState('HOT_HOLD');
  const [allergens, setAllergens] = useState('');
  const [preparedAt, setPreparedAt] = useState(toLocalInput(-1));
  const [expiresAt, setExpiresAt] = useState(toLocalInput(6));
  const [windowStart, setWindowStart] = useState(toLocalInput(0));
  const [windowEnd, setWindowEnd] = useState(toLocalInput(4));
  const [pickupAddress, setPickupAddress] = useState('14 Indiranagar 100ft Road');
  const [city, setCity] = useState('Bengaluru');
  const [publish, setPublish] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const created = await api.createDonation({
        title,
        description: description || undefined,
        category,
        quantity: Number(quantity),
        unit,
        dietary_type: dietaryType,
        storage_requirement: storage,
        allergens: allergens || undefined,
        prepared_at: new Date(preparedAt).toISOString(),
        expires_at: new Date(expiresAt).toISOString(),
        pickup_window_start: new Date(windowStart).toISOString(),
        pickup_window_end: new Date(windowEnd).toISOString(),
        pickup_address: pickupAddress,
        city,
        publish,
      });
      navigate(`/donations/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create donation');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Create Food Donation</h1>
        <p className="text-sm text-slate-600">
          Add accurate quantity, safe consumption deadline, and pickup details.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="card space-y-5 p-6">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="label" htmlFor="d-title">Food Title</label>
            <input
              id="d-title"
              required
              className="input"
              placeholder="e.g., Fresh Vegetable Pulao Trays"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div className="sm:col-span-2">
            <label className="label" htmlFor="d-desc">Description</label>
            <textarea
              id="d-desc"
              rows={2}
              className="input"
              placeholder="Packaging details, serving notes..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div>
            <label className="label" htmlFor="d-cat">Category</label>
            <select id="d-cat" className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="Prepared Meals">Prepared Meals</option>
              <option value="Bakery">Bakery</option>
              <option value="Produce">Produce</option>
              <option value="Dairy">Dairy</option>
              <option value="Packaged">Packaged</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="label" htmlFor="d-qty">Quantity</label>
              <input
                id="d-qty"
                type="number"
                step="0.5"
                min="0.5"
                required
                className="input"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
              />
            </div>
            <div>
              <label className="label" htmlFor="d-unit">Unit</label>
              <select id="d-unit" className="input" value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="kg">kg</option>
                <option value="meals">meals</option>
                <option value="trays">trays</option>
                <option value="boxes">boxes</option>
              </select>
            </div>
          </div>

          <div>
            <label className="label" htmlFor="d-diet">Dietary Type</label>
            <select id="d-diet" className="input" value={dietaryType} onChange={(e) => setDietaryType(e.target.value)}>
              <option value="VEGETARIAN">Vegetarian</option>
              <option value="VEGAN">Vegan</option>
              <option value="NON_VEGETARIAN">Non-Vegetarian</option>
              <option value="MIXED">Mixed</option>
            </select>
          </div>

          <div>
            <label className="label" htmlFor="d-storage">Storage Requirement</label>
            <select id="d-storage" className="input" value={storage} onChange={(e) => setStorage(e.target.value)}>
              <option value="HOT_HOLD">Hot Hold</option>
              <option value="AMBIENT">Ambient</option>
              <option value="CHILLED">Chilled</option>
              <option value="FROZEN">Frozen</option>
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="label" htmlFor="d-allergens">Allergens (optional)</label>
            <input
              id="d-allergens"
              className="input"
              placeholder="e.g., Dairy, Nuts, Gluten"
              value={allergens}
              onChange={(e) => setAllergens(e.target.value)}
            />
          </div>

          <div>
            <label className="label" htmlFor="d-prep">Prepared At</label>
            <input id="d-prep" type="datetime-local" required className="input" value={preparedAt} onChange={(e) => setPreparedAt(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="d-exp">Best Before / Expires At</label>
            <input id="d-exp" type="datetime-local" required className="input" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} />
          </div>

          <div>
            <label className="label" htmlFor="d-ws">Pickup Window Start</label>
            <input id="d-ws" type="datetime-local" required className="input" value={windowStart} onChange={(e) => setWindowStart(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="d-we">Pickup Window End</label>
            <input id="d-we" type="datetime-local" required className="input" value={windowEnd} onChange={(e) => setWindowEnd(e.target.value)} />
          </div>

          <div>
            <label className="label" htmlFor="d-addr">Pickup Address</label>
            <input id="d-addr" required className="input" value={pickupAddress} onChange={(e) => setPickupAddress(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="d-city">City</label>
            <input id="d-city" required className="input" value={city} onChange={(e) => setCity(e.target.value)} />
          </div>
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
          Publish immediately so verified NGOs can discover and request this donation
        </label>

        <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
          <button type="button" onClick={() => navigate('/donations')} className="btn-secondary">
            Cancel
          </button>
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? 'Saving...' : publish ? 'Create & Publish' : 'Save Draft'}
          </button>
        </div>
      </form>
    </div>
  );
}
