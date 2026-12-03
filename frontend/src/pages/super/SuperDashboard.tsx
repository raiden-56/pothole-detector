import { Box, Card, CardContent, FormControlLabel, Switch, Table, TableBody, TableCell, TableHead, TableRow, Typography }
  from '@mui/material';

import { useAiStatus, useSystemAnalytics } from '@/api/queries';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { ModeChip } from '@/components/Chips';
import { PageHeader } from '@/components/PageHeader';
import { CardsSkeleton, ErrorState, StatCard } from '@/components/States';
import type { DetectionMode } from '@/api/types';
import { OverviewBody } from '../admin/AdminDashboard';

export default function SuperDashboard() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const q = useSystemAnalytics({ include_demo: showDemo });
  const ai = useAiStatus();
  const c = q.data?.counts ?? {};
  const model = (ai.data?.model as { name?: string; version?: string } | undefined) ?? {};
  return (
    <>
      <PageHeader title="System overview" subtitle="All cities and departments · last 90 days"
        actions={<FormControlLabel control={<Switch checked={showDemo} onChange={(e) => dispatch(setShowDemo(e.target.checked))} />}
          label="Demo data" />} />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(5, 1fr)' }, mb: 2 }}>
        <StatCard label="Users" value={c.users ?? '—'} />
        <StatCard label="Cities" value={c.cities ?? '—'} />
        <StatCard label="Departments" value={c.departments ?? '—'} />
        <StatCard label="Demo reports" value={c.demo_reports ?? '—'} hint="Seeded, excluded by default" />
        <Card>
          <CardContent>
            <Typography variant="body2" color="text.secondary">AI service</Typography>
            <Box sx={{ mt: 1 }}>
              {ai.data ? <ModeChip mode={(ai.data.reachable ? ai.data.mode : 'unavailable') as DetectionMode} /> : '…'}
            </Box>
            <Typography variant="caption" color="text.secondary">
              {model.name ? `${model.name}:${model.version}` : 'No model loaded'}
            </Typography>
          </CardContent>
        </Card>
      </Box>
      {q.error ? <ErrorState error={q.error} onRetry={q.refetch} /> : !q.data ? <CardsSkeleton /> : (
        <>
          <OverviewBody data={q.data} />
          <Card sx={{ mt: 2 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Departments</Typography>
              <Table size="small">
                <TableHead><TableRow><TableCell>Department</TableCell><TableCell align="right">Total</TableCell>
                  <TableCell align="right">Open</TableCell><TableCell align="right">Repaired</TableCell></TableRow></TableHead>
                <TableBody>
                  {q.data.departments?.map((d) => (
                    <TableRow key={d.department_id}><TableCell>{d.name}</TableCell><TableCell align="right">{d.total}</TableCell>
                      <TableCell align="right">{d.open}</TableCell><TableCell align="right">{d.repaired}</TableCell></TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </>
      )}
    </>
  );
}
