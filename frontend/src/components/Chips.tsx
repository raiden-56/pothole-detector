import { Chip, type ChipProps, Tooltip } from '@mui/material';

import type { DetectionMode, ReportStatus, Severity } from '@/api/types';
import { severityColor } from '@/theme/theme';
import { STATUS_LABEL } from '@/utils/format';

const STATUS_COLOR: Record<ReportStatus, ChipProps['color']> = {
  submitted: 'default',
  ai_processing: 'default',
  under_review: 'warning',
  verified: 'primary',
  assigned: 'secondary',
  in_progress: 'secondary',
  repaired: 'success',
  rejected: 'default',
};

export function StatusChip({ status, size = 'small' }: { status: ReportStatus; size?: ChipProps['size'] }) {
  return (
    <Chip
      size={size}
      label={STATUS_LABEL[status] ?? status}
      color={STATUS_COLOR[status]}
      variant={status === 'rejected' || status === 'submitted' ? 'outlined' : 'filled'}
    />
  );
}

export function SeverityChip({ severity, score }: { severity: Severity | null; score?: number | null }) {
  if (!severity) {
    return (
      <Tooltip title="No damage above the confidence threshold, or AI was unavailable. Needs manual review.">
        <Chip size="small" variant="outlined" label="Not assessed" />
      </Tooltip>
    );
  }
  const c = severityColor[severity];
  return (
    <Tooltip title="Inspection-priority estimate from image evidence — not a physical measurement">
      <Chip
        size="small"
        label={`${severity[0].toUpperCase()}${severity.slice(1)}${score != null ? ` · ${Math.round(score)}` : ''}`}
        sx={{ bgcolor: c, color: '#fff' }}
      />
    </Tooltip>
  );
}

export function DemoChip() {
  return (
    <Tooltip title="Seeded demonstration data — not a real report and not produced by the AI model">
      <Chip size="small" label="DEMO" variant="outlined" color="warning" sx={{ borderStyle: 'dashed' }} />
    </Tooltip>
  );
}

const MODE: Record<DetectionMode, { label: string; color: ChipProps['color']; tip: string }> = {
  model: { label: 'AI model', color: 'primary', tip: 'Detections produced by the trained model' },
  demo: { label: 'AI demo mode', color: 'warning', tip: 'No trained model configured — no detections were produced' },
  unavailable: { label: 'AI unavailable', color: 'error', tip: 'The AI service could not be reached' },
  pending: { label: 'AI pending', color: 'default', tip: 'Analysis not finished yet' },
};

export function ModeChip({ mode }: { mode: DetectionMode }) {
  const m = MODE[mode] ?? MODE.pending;
  return (
    <Tooltip title={m.tip}>
      <Chip size="small" variant="outlined" color={m.color} label={m.label} />
    </Tooltip>
  );
}
