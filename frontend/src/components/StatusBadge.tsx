export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toUpperCase();
  let classes = 'bg-slate-100 text-slate-700 border-slate-200';

  if (['PUBLISHED', 'VERIFIED', 'APPROVED', 'COMPLETED', 'DELIVERED'].includes(normalized)) {
    classes = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (['PENDING', 'REQUESTED', 'OPEN', 'DRAFT'].includes(normalized)) {
    classes = 'bg-amber-50 text-amber-700 border-amber-200';
  } else if (['ASSIGNED', 'ACCEPTED', 'PICKED_UP', 'EN_ROUTE_PICKUP'].includes(normalized)) {
    classes = 'bg-sky-50 text-sky-700 border-sky-200';
  } else if (['REJECTED', 'CANCELLED', 'FAILED', 'EXPIRED', 'SUSPENDED'].includes(normalized)) {
    classes = 'bg-rose-50 text-rose-700 border-rose-200';
  }

  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${classes}`}>
      {normalized.replaceAll('_', ' ')}
    </span>
  );
}
