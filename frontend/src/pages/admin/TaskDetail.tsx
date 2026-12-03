import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import { Alert, Box, Button, Card, CardContent, Chip, MenuItem, Stack, TextField, Typography } from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';

import { api, errorMessage } from '@/api/client';
import { useTask } from '@/api/queries';
import type { TaskDetail as TaskDetailT } from '@/api/types';
import { SeverityChip, StatusChip } from '@/components/Chips';
import { NoteDialog } from '@/components/Dialogs';
import { PageHeader } from '@/components/PageHeader';
import { ErrorState, ListSkeleton } from '@/components/States';
import { fmtDate, fmtDateTime } from '@/utils/format';
import { TASK_STATUS_LABEL } from './Tasks';

const NEXT: Record<string, { value: string; label: string }[]> = {
  pending: [{ value: 'in_progress', label: 'Start work' }, { value: 'cancelled', label: 'Cancel task' }],
  in_progress: [{ value: 'completed', label: 'Mark completed' }, { value: 'cancelled', label: 'Cancel task' }],
};

function PhotoStrip({ title, urls }: { title: string; urls: string[] }) {
  return (
    <Box sx={{ flex: 1, minWidth: 0 }}>
      <Typography variant="subtitle2" gutterBottom>{title}</Typography>
      {urls.length ? (
        <Stack spacing={1}>{urls.map((u) => <img key={u} src={u} alt={title} style={{ width: '100%', borderRadius: 8 }} />)}</Stack>
      ) : <Box sx={{ p: 3, borderRadius: 2, border: 1, borderStyle: 'dashed', borderColor: 'divider', textAlign: 'center' }}>
        <Typography variant="body2" color="text.secondary">No photos yet</Typography></Box>}
    </Box>
  );
}

export default function TaskDetail() {
  const id = Number(useParams().id);
  const qc = useQueryClient();
  const { data: t, isLoading, error } = useTask(id);
  const [kind, setKind] = useState('progress');
  const [note, setNote] = useState('');
  const [status, setStatus] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [rejecting, setRejecting] = useState(false);
  const onDone = (data: TaskDetailT) => {
    qc.setQueryData(['task', id], data);
    qc.invalidateQueries({ queryKey: ['tasks'] });
    qc.invalidateQueries({ queryKey: ['report', data.report_id] });
  };
  const update = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append('kind', kind);
      if (note) form.append('note', note);
      if (status) form.append('status', status);
      if (file) form.append('file', file);
      return api.upload<TaskDetailT>(`/maintenance/tasks/${id}/updates`, form);
    },
    onSuccess: (d) => { onDone(d); setNote(''); setStatus(''); setFile(null); },
  });
  const verify = useMutation({
    mutationFn: (b: { approved: boolean; note?: string }) => api.post<TaskDetailT>(`/maintenance/tasks/${id}/verify`, b),
    onSuccess: (d) => { onDone(d); setRejecting(false); },
  });

  if (error) return <ErrorState error={error} />;
  if (isLoading || !t) return <ListSkeleton />;
  const closed = t.status === 'verified' || t.status === 'cancelled';
  return (
    <>
      <Button component={Link} to="/admin/tasks" startIcon={<ArrowBackIcon />} sx={{ mb: 1 }}>Tasks</Button>
      <PageHeader title={`Task #${t.id}`}
        chips={<><Chip label={TASK_STATUS_LABEL[t.status]} color={t.status === 'verified' ? 'primary' : 'default'} />
          <SeverityChip severity={t.priority} /></>}
        subtitle={<>Report <Link to={`/admin/reports/${t.report_id}`}>{t.report_reference}</Link> · {t.team_name ?? 'no team'} ·
          due {fmtDate(t.due_date)}{t.is_overdue && ' (overdue)'}</>}
        actions={<StatusChip status={t.report_status} size="medium" />} />

      {t.status === 'completed' && (
        <Card sx={{ mb: 2, borderColor: 'secondary.main' }}>
          <CardContent>
            <Typography variant="h6">Verify the repair</Typography>
            <Typography color="text.secondary" sx={{ mb: 1.5 }}>Compare the before and after photos. Approving marks the report repaired and notifies the citizen.</Typography>
            {verify.error && <Alert severity="error" sx={{ mb: 1 }}>{errorMessage(verify.error)}</Alert>}
            <Stack direction="row" spacing={1}>
              <Button variant="contained" disabled={verify.isPending} onClick={() => verify.mutate({ approved: true })}>Approve repair</Button>
              <Button color="error" variant="outlined" onClick={() => setRejecting(true)}>Reject — send back</Button>
            </Stack>
          </CardContent>
        </Card>
      )}

      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '3fr 2fr' }, alignItems: 'start' }}>
        <Stack spacing={2}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Before / after</Typography>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                <PhotoStrip title="Before" urls={t.before_images} />
                <PhotoStrip title="After" urls={t.after_images} />
              </Stack>
            </CardContent>
          </Card>
          {!closed && (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>Add update</Typography>
                {update.error && <Alert severity="error" sx={{ mb: 1 }}>{errorMessage(update.error)}</Alert>}
                <Stack spacing={2} component="form" onSubmit={(e) => { e.preventDefault(); update.mutate(); }}>
                  <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                    <TextField select label="Type" value={kind} onChange={(e) => setKind(e.target.value)} sx={{ minWidth: 160 }}>
                      <MenuItem value="progress">Progress note</MenuItem>
                      <MenuItem value="before">Before photo</MenuItem>
                      <MenuItem value="after">After photo</MenuItem>
                      <MenuItem value="inspection">Inspection</MenuItem>
                    </TextField>
                    <TextField select label="Change status" value={status} onChange={(e) => setStatus(e.target.value)} sx={{ minWidth: 180 }}>
                      <MenuItem value="">No change</MenuItem>
                      {(NEXT[t.status] ?? []).map((s) => <MenuItem key={s.value} value={s.value}>{s.label}</MenuItem>)}
                    </TextField>
                  </Stack>
                  <TextField label="Note" multiline minRows={2} value={note} onChange={(e) => setNote(e.target.value)} />
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                    <Button component="label" variant="outlined">
                      {file ? file.name : 'Attach photo'}
                      <input hidden type="file" accept="image/jpeg,image/png,image/webp" capture="environment"
                        onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                    </Button>
                    {file && <Button onClick={() => setFile(null)}>Remove</Button>}
                  </Stack>
                  <Button type="submit" variant="contained" disabled={update.isPending || !(note || status || file)}>Save update</Button>
                </Stack>
              </CardContent>
            </Card>
          )}
        </Stack>
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom>Inspection history</Typography>
            {t.notes && <Alert severity="info" sx={{ mb: 2 }}>{t.notes}</Alert>}
            <Stack spacing={1.5}>
              {t.updates.length === 0 && <Typography color="text.secondary">No updates yet.</Typography>}
              {[...t.updates].reverse().map((u) => (
                <Box key={u.id} sx={{ borderLeft: 3, borderColor: u.kind === 'after' ? 'primary.main' : 'divider', pl: 1.5 }}>
                  <Typography variant="subtitle2">{u.kind}{u.status && ` → ${TASK_STATUS_LABEL[u.status] ?? u.status}`}</Typography>
                  <Typography variant="caption" color="text.secondary">{fmtDateTime(u.created_at)}</Typography>
                  {u.note && <Typography variant="body2">{u.note}</Typography>}
                  {u.media_url && <img src={u.media_url} alt={u.kind} style={{ width: 120, borderRadius: 6, marginTop: 4 }} />}
                </Box>
              ))}
            </Stack>
          </CardContent>
        </Card>
      </Box>
      <NoteDialog open={rejecting} title="Send repair back" confirmLabel="Send back" required busy={verify.isPending}
        description="Explain what is not acceptable. The task returns to In progress."
        onClose={() => setRejecting(false)} onConfirm={(n) => verify.mutate({ approved: false, note: n })} />
    </>
  );
}
