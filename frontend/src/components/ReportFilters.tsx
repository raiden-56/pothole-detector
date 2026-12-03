import { Button, FormControlLabel, MenuItem, Stack, Switch, TextField } from '@mui/material';

import { useCategories } from '@/api/queries';
import type { Filters } from '@/api/queries';
import { STATUS_LABEL, STATUS_ORDER } from '@/utils/format';

export interface ReportFilterValues {
  status?: string;
  severity?: string;
  category?: string;
  date_from?: string;
  date_to?: string;
  q?: string;
}

export function toQuery(v: ReportFilterValues, showDemo: boolean): Filters {
  return {
    ...v,
    date_from: v.date_from ? `${v.date_from}T00:00:00` : undefined,
    date_to: v.date_to ? `${v.date_to}T23:59:59` : undefined,
    include_demo: showDemo,
  };
}

export function ReportFilters({ value, onChange, showDemo, onShowDemo, showSearch = true }: {
  value: ReportFilterValues; onChange: (v: ReportFilterValues) => void; showDemo: boolean;
  onShowDemo: (v: boolean) => void; showSearch?: boolean;
}) {
  const { data: categories } = useCategories();
  const set = (k: keyof ReportFilterValues) => (e: { target: { value: string } }) =>
    onChange({ ...value, [k]: e.target.value || undefined });
  return (
    <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1.5, alignItems: 'center', mb: 2 }}>
      {showSearch && (
        <TextField label="Reference" placeholder="SR-2026-…" value={value.q ?? ''} onChange={set('q')}
          sx={{ width: 160 }} />
      )}
      <TextField select label="Status" value={value.status ?? ''} onChange={set('status')} sx={{ minWidth: 150 }}>
        <MenuItem value="">All statuses</MenuItem>
        {STATUS_ORDER.map((s) => <MenuItem key={s} value={s}>{STATUS_LABEL[s]}</MenuItem>)}
      </TextField>
      <TextField select label="Severity" value={value.severity ?? ''} onChange={set('severity')} sx={{ minWidth: 130 }}>
        <MenuItem value="">All</MenuItem>
        {['critical', 'high', 'medium', 'low'].map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
      </TextField>
      <TextField select label="Damage type" value={value.category ?? ''} onChange={set('category')} sx={{ minWidth: 170 }}>
        <MenuItem value="">All types</MenuItem>
        {categories?.map((c) => <MenuItem key={c.code} value={c.code}>{c.name}</MenuItem>)}
      </TextField>
      <TextField type="date" label="From" value={value.date_from ?? ''} onChange={set('date_from')}
        InputLabelProps={{ shrink: true }} />
      <TextField type="date" label="To" value={value.date_to ?? ''} onChange={set('date_to')}
        InputLabelProps={{ shrink: true }} />
      <FormControlLabel control={<Switch checked={showDemo} onChange={(e) => onShowDemo(e.target.checked)} />}
        label="Include demo data" />
      {Object.values(value).some(Boolean) && <Button onClick={() => onChange({})}>Clear</Button>}
    </Stack>
  );
}
