import { Alert, Box, FormControlLabel, MenuItem, Stack, Switch, TextField } from '@mui/material';
import { useState } from 'react';

import { useOverview } from '@/api/queries';
import type { Overview } from '@/api/types';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { ChartCard, HBarChart, SeverityBars, TrendChart } from '@/components/Charts';
import { PageHeader } from '@/components/PageHeader';
import { CardsSkeleton, ErrorState, StatCard } from '@/components/States';
import { STATUS_LABEL } from '@/utils/format';

export function OverviewBody({ data }: { data: Overview }) {
  const t = data.totals;
  const statusRows = Object.entries(data.by_status).map(([k, v]) => ({
    name: STATUS_LABEL[k as keyof typeof STATUS_LABEL] ?? k, value: v }));
  return (
    <>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' }, mb: 2 }}>
        <StatCard label="Awaiting review" value={t.awaiting_review} tone="warning" />
        <StatCard label="Open critical" value={t.critical_open} tone="error" hint="Inspection priority estimate" />
        <StatCard label="Overdue tasks" value={t.overdue_tasks} tone={t.overdue_tasks ? 'error' : 'default'} />
        <StatCard label="Avg. time to verified repair" value={t.avg_repair_hours != null ? `${Math.round(t.avg_repair_hours / 24 * 10) / 10} d` : '—'}
          tone="success" hint={`${t.repaired} repaired of ${t.reports}`} />
      </Box>
      {(data.by_detection_mode.demo ?? 0) > 0 && (
        <Alert severity="warning" variant="outlined" sx={{ mb: 2 }}>
          {data.by_detection_mode.demo} report(s) were processed in AI demo mode (no trained model) and need manual assessment.
        </Alert>
      )}
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '2fr 1fr' } }}>
        <ChartCard title="Reports vs verified repairs" subtitle="Per day">
          <TrendChart data={data.timeseries} />
        </ChartCard>
        <ChartCard title="Open reports by severity">
          <SeverityBars data={data.by_severity} />
        </ChartCard>
        <ChartCard title="Detections by damage type" subtitle="Excludes detections rejected by reviewers">
          <HBarChart data={data.by_category.map((c) => ({ name: c.name, value: c.count }))} valueLabel="Detections" />
        </ChartCard>
        <ChartCard title="Reports by status">
          <HBarChart data={statusRows} valueLabel="Reports" />
        </ChartCard>
      </Box>
    </>
  );
}

export default function AdminDashboard() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const [days, setDays] = useState(30);
  const q = useOverview({ days, include_demo: showDemo });
  return (
    <>
      <PageHeader title="Department dashboard" actions={
        <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
          <TextField select label="Period" value={days} onChange={(e) => setDays(Number(e.target.value))}>
            {[7, 30, 90, 365].map((d) => <MenuItem key={d} value={d}>Last {d} days</MenuItem>)}
          </TextField>
          <FormControlLabel control={<Switch checked={showDemo} onChange={(e) => dispatch(setShowDemo(e.target.checked))} />}
            label="Demo data" />
        </Stack>
      } />
      {q.error ? <ErrorState error={q.error} onRetry={q.refetch} /> : !q.data ? <CardsSkeleton /> : <OverviewBody data={q.data} />}
    </>
  );
}
