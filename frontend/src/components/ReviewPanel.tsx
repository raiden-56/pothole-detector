import AssignmentIndOutlinedIcon from '@mui/icons-material/AssignmentIndOutlined';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import DoNotDisturbOnOutlinedIcon from '@mui/icons-material/DoNotDisturbOnOutlined';
import ReplayOutlinedIcon from '@mui/icons-material/ReplayOutlined';
import { Alert, Box, Button, Card, CardContent, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack,
  TextField, Typography } from '@mui/material';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { api, errorMessage } from '@/api/client';
import { useDuplicates, useInvalidateReport, useTeams } from '@/api/queries';
import type { ReportDetail, TaskDetail } from '@/api/types';
import { toIsoDate } from '@/utils/format';
import { NoteDialog } from './Dialogs';

const DUE_DAYS: Record<string, number> = { critical: 1, high: 3, medium: 14, low: 30 };

export function ReviewPanel({ report }: { report: ReportDetail }) {
  const invalidate = useInvalidateReport(report.id);
  const navigate = useNavigate();
  const [dialog, setDialog] = useState<'verify' | 'reject' | 'reopen' | 'assign' | null>(null);
  const status = useMutation({
    mutationFn: (b: { status: string; note?: string }) => api.post(`/reports/${report.id}/status`, b),
    onSuccess: () => { setDialog(null); invalidate(); },
  });
  const reprocess = useMutation({ mutationFn: () => api.post(`/reports/${report.id}/reprocess`), onSuccess: invalidate });
  const dups = useDuplicates(report.id, true);
  const resolveDup = useMutation({
    mutationFn: ({ id, action }: { id: number; action: 'confirm' | 'dismiss' }) =>
      api.post(`/reports/${report.id}/duplicates/${id}`, { action }),
    onSuccess: invalidate,
  });
  const pendingDups = dups.data?.filter((d) => d.status === 'suggested') ?? [];
  const s = report.status;

  return (
    <Card sx={{ borderColor: 'secondary.main' }}>
      <CardContent>
        <Typography variant="h6" gutterBottom>Review</Typography>
        {(status.error || reprocess.error) && <Alert severity="error" sx={{ mb: 1 }}>{errorMessage(status.error ?? reprocess.error)}</Alert>}
        <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
          {s === 'under_review' && (
            <Button variant="contained" startIcon={<CheckCircleOutlineIcon />} onClick={() => setDialog('verify')}>
              Verify damage
            </Button>
          )}
          {s === 'verified' && (
            <Button variant="contained" color="secondary" startIcon={<AssignmentIndOutlinedIcon />} onClick={() => setDialog('assign')}>
              Assign maintenance
            </Button>
          )}
          {['under_review', 'verified', 'submitted', 'ai_processing', 'assigned'].includes(s) && (
            <Button color="error" variant="outlined" startIcon={<DoNotDisturbOnOutlinedIcon />} onClick={() => setDialog('reject')}>
              Reject
            </Button>
          )}
          {s === 'rejected' && <Button variant="outlined" onClick={() => setDialog('reopen')}>Reopen</Button>}
          {s === 'under_review' && (
            <Button startIcon={<ReplayOutlinedIcon />} disabled={reprocess.isPending} onClick={() => reprocess.mutate()}>
              Re-run AI
            </Button>
          )}
          {report.active_task_id && (
            <Button component={Link} to={`/admin/tasks/${report.active_task_id}`}>Open maintenance task →</Button>
          )}
        </Stack>
        {report.reviewer_notes && (
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>Reviewer note: {report.reviewer_notes}</Typography>
        )}

        {pendingDups.length > 0 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="subtitle2" gutterBottom>Possible duplicates</Typography>
            <Stack spacing={1}>
              {pendingDups.map((d) => (
                <Box key={d.id} sx={{ p: 1.25, border: 1, borderColor: 'divider', borderRadius: 2 }}>
                  <Typography variant="body2">
                    <Link to={`/admin/reports/${d.duplicate_of_id}`}>{d.duplicate_of_reference}</Link> · score{' '}
                    {Math.round(d.score * 100)}% · {Math.round(d.distance_m)} m away
                    {d.hash_distance !== null && ` · image distance ${d.hash_distance}/64`}
                  </Typography>
                  <Stack direction="row" spacing={1} sx={{ mt: 0.5 }}>
                    <Button size="small" color="error" onClick={() => resolveDup.mutate({ id: d.id, action: 'confirm' })}>
                      Confirm duplicate (closes this report)
                    </Button>
                    <Button size="small" onClick={() => resolveDup.mutate({ id: d.id, action: 'dismiss' })}>Not a duplicate</Button>
                  </Stack>
                </Box>
              ))}
            </Stack>
          </Box>
        )}
      </CardContent>

      <NoteDialog open={dialog === 'verify'} title="Verify this damage" confirmLabel="Verify" busy={status.isPending}
        description="Confirms the damage is real and needs maintenance. The citizen is notified."
        onClose={() => setDialog(null)} onConfirm={(note) => status.mutate({ status: 'verified', note: note || undefined })} />
      <NoteDialog open={dialog === 'reject'} title="Reject report" confirmLabel="Reject" required busy={status.isPending}
        description="Explain why (e.g. not road damage, outside jurisdiction). The citizen sees this note."
        onClose={() => setDialog(null)} onConfirm={(note) => status.mutate({ status: 'rejected', note })} />
      <NoteDialog open={dialog === 'reopen'} title="Reopen for review" confirmLabel="Reopen" busy={status.isPending}
        onClose={() => setDialog(null)} onConfirm={(note) => status.mutate({ status: 'under_review', note: note || undefined })} />
      {dialog === 'assign' && (
        <AssignDialog report={report} onClose={() => setDialog(null)}
          onDone={(t) => { invalidate(); navigate(`/admin/tasks/${t.id}`); }} />
      )}
    </Card>
  );
}

function AssignDialog({ report, onClose, onDone }: { report: ReportDetail; onClose: () => void; onDone: (t: TaskDetail) => void }) {
  const teams = useTeams();
  const sev = report.severity ?? 'medium';
  const [form, setForm] = useState({
    team_id: '' as number | '',
    priority: sev,
    due: toIsoDate(new Date(Date.now() + DUE_DAYS[sev] * 86400_000)),
    notes: '',
  });
  const create = useMutation({
    mutationFn: () => api.post<TaskDetail>('/maintenance/tasks', {
      report_id: report.id, team_id: form.team_id || null, priority: form.priority,
      due_date: `${form.due}T18:00:00`, notes: form.notes || null,
    }),
    onSuccess: onDone,
  });
  const active = teams.data?.filter((t) => t.is_active) ?? [];
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Assign maintenance — {report.reference}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {create.error && <Alert severity="error">{errorMessage(create.error)}</Alert>}
          <TextField select label="Team" value={form.team_id} onChange={(e) => setForm({ ...form, team_id: Number(e.target.value) })}
            helperText={!active.length ? 'No teams yet — create one under Maintenance → Teams' : undefined}>
            {active.map((t) => <MenuItem key={t.id} value={t.id}>{t.name} · {t.open_tasks} open</MenuItem>)}
          </TextField>
          <TextField select label="Priority" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as typeof sev })}>
            {['critical', 'high', 'medium', 'low'].map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
          </TextField>
          <TextField type="date" label="Repair deadline" value={form.due} onChange={(e) => setForm({ ...form, due: e.target.value })}
            InputLabelProps={{ shrink: true }} />
          <TextField label="Instructions" multiline minRows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={create.isPending} onClick={() => create.mutate()}>Create task</Button>
      </DialogActions>
    </Dialog>
  );
}
