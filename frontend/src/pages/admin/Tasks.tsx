import { Card, Chip, FormControlLabel, Stack, Switch, Tab, Table, TableBody, TableCell, TableContainer, TableHead,
  TablePagination, TableRow, Tabs, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useTasks } from '@/api/queries';
import { SeverityChip, StatusChip } from '@/components/Chips';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { fmtDate } from '@/utils/format';

const TABS = [
  { value: 'pending,in_progress', label: 'Active' },
  { value: 'completed', label: 'Awaiting verification' },
  { value: 'verified', label: 'Verified' },
  { value: 'cancelled', label: 'Cancelled' },
];

export const TASK_STATUS_LABEL: Record<string, string> = {
  pending: 'Pending', in_progress: 'In progress', completed: 'Completed', verified: 'Verified', cancelled: 'Cancelled',
};

export default function Tasks() {
  const navigate = useNavigate();
  const [status, setStatus] = useState(TABS[0].value);
  const [overdue, setOverdue] = useState(false);
  const [page, setPage] = useState(0);
  const q = useTasks({ status, overdue, page: page + 1, page_size: 25 });
  return (
    <>
      <PageHeader title="Maintenance tasks" subtitle="Assign from a verified report; close with before/after photos."
        actions={<FormControlLabel control={<Switch checked={overdue} onChange={(e) => setOverdue(e.target.checked)} />}
          label="Overdue only" />} />
      <Tabs value={status} onChange={(_, v) => { setStatus(v); setPage(0); }} sx={{ mb: 2 }} variant="scrollable">
        {TABS.map((t) => <Tab key={t.value} value={t.value} label={t.label} />)}
      </Tabs>
      {q.error ? <ErrorState error={q.error} onRetry={q.refetch} /> : q.isLoading ? <ListSkeleton /> : !q.data?.items.length ? (
        <EmptyState title="No tasks here" description="Verify a report, then use “Assign maintenance” on it." />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Task</TableCell><TableCell>Report</TableCell><TableCell>Team</TableCell>
                  <TableCell>Priority</TableCell><TableCell>Status</TableCell><TableCell>Due</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {q.data.items.map((t) => (
                  <TableRow key={t.id} hover sx={{ cursor: 'pointer' }} onClick={() => navigate(`/admin/tasks/${t.id}`)}>
                    <TableCell>#{t.id}</TableCell>
                    <TableCell>
                      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                        <Typography variant="body2" className="mono">{t.report_reference}</Typography>
                        <StatusChip status={t.report_status} />
                      </Stack>
                    </TableCell>
                    <TableCell>{t.team_name ?? 'Unassigned'}</TableCell>
                    <TableCell><SeverityChip severity={t.priority} /></TableCell>
                    <TableCell><Chip size="small" variant="outlined" label={TASK_STATUS_LABEL[t.status]} /></TableCell>
                    <TableCell>
                      <Typography variant="body2" color={t.is_overdue ? 'error' : undefined} sx={{ fontWeight: t.is_overdue ? 600 : 400 }}>
                        {fmtDate(t.due_date)}{t.is_overdue && ' · overdue'}
                      </Typography>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination component="div" count={q.data.total} page={page} rowsPerPage={25} rowsPerPageOptions={[25]}
            onPageChange={(_, p) => setPage(p)} />
        </Card>
      )}
    </>
  );
}
