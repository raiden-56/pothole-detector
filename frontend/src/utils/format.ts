import type { ReportStatus } from '@/api/types';

export const STATUS_LABEL: Record<ReportStatus, string> = {
  submitted: 'Submitted',
  ai_processing: 'AI processing',
  under_review: 'Under review',
  verified: 'Verified',
  assigned: 'Assigned',
  in_progress: 'In progress',
  repaired: 'Repaired',
  rejected: 'Rejected',
};

export const STATUS_ORDER: ReportStatus[] = [
  'submitted', 'ai_processing', 'under_review', 'verified', 'assigned', 'in_progress', 'repaired', 'rejected',
];

export const CATEGORY_LABEL: Record<string, string> = {
  pothole: 'Pothole',
  longitudinal_crack: 'Longitudinal crack',
  transverse_crack: 'Transverse crack',
  alligator_crack: 'Alligator crack',
  surface_deterioration: 'Surface deterioration',
  damaged_patch: 'Damaged patch',
};

export const categoryLabel = (code: string) => CATEGORY_LABEL[code] ?? code.replace(/_/g, ' ');

const dtf = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const df = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

export const fmtDateTime = (iso?: string | null) => (iso ? dtf.format(new Date(withZ(iso))) : '—');
export const fmtDate = (iso?: string | null) => (iso ? df.format(new Date(withZ(iso))) : '—');

/** SQLite test DBs return naive timestamps; treat them as UTC. */
function withZ(iso: string) {
  return /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
}

export function timeAgo(iso: string): string {
  const s = Math.round((Date.now() - new Date(withZ(iso)).getTime()) / 1000);
  if (s < 60) return 'just now';
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const d = Math.round(h / 24);
  return d < 30 ? `${d} d ago` : fmtDate(iso);
}

export const pct = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined ? '—' : `${(v * 100).toFixed(digits)}%`;

export const fmtCoord = (lat?: number | null, lon?: number | null) =>
  lat === null || lat === undefined || lon === null || lon === undefined ? '—' : `${lat.toFixed(5)}, ${lon.toFixed(5)}`;

export function toIsoDate(d: Date) {
  return d.toISOString().slice(0, 10);
}
