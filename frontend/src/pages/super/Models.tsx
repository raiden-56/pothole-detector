import FileDownloadOutlinedIcon from '@mui/icons-material/FileDownloadOutlined';
import { Alert, AlertTitle, Box, Button, Card, CardContent, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { api, downloadFile, errorMessage } from '@/api/client';
import { useModels } from '@/api/queries';
import type { ModelVersion } from '@/api/types';
import { ChartCard, HBarChart } from '@/components/Charts';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { fmtDate, pct } from '@/utils/format';

interface AiServiceStatus {
  reachable: boolean; mode: string; message?: string | null; registry_active: string | null; matches_registry: boolean;
  model?: { name?: string; version?: string; backend?: string; classes?: string[]; providers?: string[] } | null;
}

export default function Models() {
  const qc = useQueryClient();
  const models = useModels();
  const status = useQuery({ queryKey: ['ai-service-status'], queryFn: () => api.get<AiServiceStatus>('/models/ai-service') });
  const [registering, setRegistering] = useState(false);
  const [evalFor, setEvalFor] = useState<ModelVersion | null>(null);
  const [selected, setSelected] = useState<ModelVersion | null>(null);
  const [exportErr, setExportErr] = useState<string | null>(null);
  const refresh = () => { qc.invalidateQueries({ queryKey: ['models'] }); qc.invalidateQueries({ queryKey: ['ai-service-status'] }); };
  const activate = useMutation({ mutationFn: (id: number) => api.post(`/models/${id}/activate`), onSuccess: refresh });
  const s = status.data;
  const shown = selected ?? models.data?.find((m) => m.is_active) ?? models.data?.[0] ?? null;
  const lastEval = shown?.evaluations.at(-1);

  return (
    <>
      <PageHeader title="AI models" subtitle="What the inference service runs, and how each version scored on held-out test data."
        actions={<>
          <Button startIcon={<FileDownloadOutlinedIcon />} onClick={() => downloadFile('/models/training-export',
            'smartroad-verified-yolo.zip').catch((e) => setExportErr(errorMessage(e)))}>Export verified annotations</Button>
          <Button variant="contained" onClick={() => setRegistering(true)}>Register version</Button>
        </>} />
      {exportErr && <Alert severity="error" sx={{ mb: 2 }}>{exportErr}</Alert>}
      {s && (
        <Alert sx={{ mb: 2 }} variant="outlined"
          severity={!s.reachable ? 'error' : s.mode === 'demo' ? 'warning' : s.matches_registry ? 'success' : 'info'}>
          <AlertTitle>
            {!s.reachable ? 'AI service unreachable' : s.mode === 'demo' ? 'AI service in demo mode — no model loaded'
              : `Running ${s.model?.name}:${s.model?.version} (${s.model?.backend}${s.model?.providers ? `, ${s.model.providers[0]}` : ''})`}
          </AlertTitle>
          {s.mode === 'demo' && 'Train a model (docs/TRAINING.md), set MODEL_PATH on the AI service and restart it. Until then reports get no automatic detections.'}
          {s.reachable && s.mode === 'model' && (s.matches_registry ? 'Matches the active registry version.'
            : `Registry active version: ${s.registry_active ?? 'none'} — register/activate the deployed version to keep monitoring accurate.`)}
          {s.model?.classes?.length ? <><br />Classes: {s.model.classes.join(', ')}</> : null}
        </Alert>
      )}
      {models.error ? <ErrorState error={models.error} /> : models.isLoading ? <ListSkeleton /> : !models.data?.length ? (
        <EmptyState title="No model versions registered"
          description="After training, run training/register_model.py or use “Register version” to record its test metrics." />
      ) : (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', xl: '3fr 2fr' }, alignItems: 'start' }}>
          <Card>
            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow><TableCell>Version</TableCell><TableCell>Arch.</TableCell><TableCell align="right">Precision</TableCell>
                    <TableCell align="right">Recall</TableCell><TableCell align="right">mAP50</TableCell>
                    <TableCell align="right">mAP50-95</TableCell><TableCell /></TableRow>
                </TableHead>
                <TableBody>
                  {models.data.map((m) => {
                    const e = m.evaluations.at(-1);
                    return (
                      <TableRow key={m.id} hover selected={shown?.id === m.id} onClick={() => setSelected(m)} sx={{ cursor: 'pointer' }}>
                        <TableCell>
                          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                            <Typography variant="body2" className="mono">{m.name}:{m.version}</Typography>
                            {m.is_active && <Chip size="small" color="primary" label="Active" />}
                          </Stack>
                          <Typography variant="caption" color="text.secondary">{fmtDate(m.created_at)}{e && ` · ${e.dataset}`}</Typography>
                        </TableCell>
                        <TableCell>{m.architecture ?? '—'}</TableCell>
                        <TableCell align="right">{pct(e?.precision, 1)}</TableCell>
                        <TableCell align="right">{pct(e?.recall, 1)}</TableCell>
                        <TableCell align="right"><b>{pct(e?.map50, 1)}</b></TableCell>
                        <TableCell align="right">{pct(e?.map50_95, 1)}</TableCell>
                        <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                          <Button size="small" onClick={(ev) => { ev.stopPropagation(); setEvalFor(m); }}>Add metrics</Button>
                          {!m.is_active && <Button size="small" onClick={(ev) => { ev.stopPropagation(); activate.mutate(m.id); }}>Activate</Button>}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>
          {shown && (lastEval ? (
            <ChartCard title={`Per-class AP50 · ${shown.name}:${shown.version}`}
              subtitle={`${lastEval.dataset} (${lastEval.split}${lastEval.num_images ? `, ${lastEval.num_images} images` : ''})`}>
              <HBarChart valueLabel="AP50 (%)" data={Object.entries(lastEval.per_class)
                .filter(([, v]) => v.ap50 != null)
                .map(([k, v]) => ({ name: k.replace(/_/g, ' '), value: Math.round((v.ap50 as number) * 1000) / 10 }))} />
            </ChartCard>
          ) : <Card><CardContent><Typography color="text.secondary">No evaluation recorded for this version.</Typography></CardContent></Card>)}
        </Box>
      )}
      {registering && <RegisterDialog onClose={() => setRegistering(false)} onDone={refresh} />}
      {evalFor && <EvaluationDialog model={evalFor} onClose={() => setEvalFor(null)} onDone={refresh} />}
    </>
  );
}

function RegisterDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [f, setF] = useState({ name: 'smartroad-yolo', version: '', architecture: 'yolov8s', file_uri: '', training_data: '', notes: '' });
  const m = useMutation({ mutationFn: () => api.post('/models', f), onSuccess: () => { onDone(); onClose(); } });
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Register model version</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {m.error && <Alert severity="error">{errorMessage(m.error)}</Alert>}
          {(Object.keys(f) as (keyof typeof f)[]).map((k) => (
            <TextField key={k} label={k.replace('_', ' ')} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}
              required={k === 'name' || k === 'version'} multiline={k === 'notes'} />
          ))}
        </Stack>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!f.version || m.isPending} onClick={() => m.mutate()}>Register</Button></DialogActions>
    </Dialog>
  );
}

function EvaluationDialog({ model, onClose, onDone }: { model: ModelVersion; onClose: () => void; onDone: () => void }) {
  const [text, setText] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const m = useMutation({
    mutationFn: (body: unknown) => api.post(`/models/${model.id}/evaluations`, body),
    onSuccess: () => { onDone(); onClose(); },
  });
  const submit = () => {
    try {
      const ev = JSON.parse(text);
      setErr(null);
      m.mutate({ dataset: ev.dataset ?? 'held-out test', split: ev.split ?? 'test', precision: ev.precision, recall: ev.recall,
        map50: ev.map50, map50_95: ev.map50_95, num_images: ev.num_images ?? null, per_class: ev.per_class ?? {},
        notes: ev.evaluator ? `evaluator=${ev.evaluator}` : null });
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>Add evaluation — {model.name}:{model.version}</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          Paste the evaluation.json written by <span className="mono">training/evaluate.py</span> (test split only).
        </Typography>
        {(err || m.error) && <Alert severity="error" sx={{ mb: 1 }}>{err ?? errorMessage(m.error)}</Alert>}
        <TextField fullWidth multiline minRows={10} value={text} onChange={(e) => setText(e.target.value)}
          inputProps={{ className: 'mono', 'aria-label': 'evaluation JSON' }} />
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!text || m.isPending} onClick={submit}>Save</Button></DialogActions>
    </Dialog>
  );
}
