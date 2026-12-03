import { Alert, Button, Card, CardContent, Stack, TextField, Typography } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { api, errorMessage } from '@/api/client';
import { PageHeader } from '@/components/PageHeader';
import { ErrorState, ListSkeleton } from '@/components/States';
import { fmtDateTime } from '@/utils/format';

interface ConfigRow { key: string; value: Record<string, unknown>; description: string; updated_at: string | null }

function ConfigEditor({ row }: { row: ConfigRow }) {
  const qc = useQueryClient();
  const [text, setText] = useState(JSON.stringify(row.value, null, 2));
  const [parseError, setParseError] = useState<string | null>(null);
  useEffect(() => setText(JSON.stringify(row.value, null, 2)), [row.value]);
  const save = useMutation({
    mutationFn: (value: unknown) => api.put(`/admin/config/${row.key}`, { value }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['config'] }),
  });
  const submit = () => {
    try {
      const parsed = JSON.parse(text);
      setParseError(null);
      save.mutate(parsed);
    } catch (e) {
      setParseError((e as Error).message);
    }
  };
  return (
    <Card>
      <CardContent>
        <Typography variant="h6" className="mono">{row.key}</Typography>
        <Typography variant="body2" color="text.secondary">{row.description}</Typography>
        <Typography variant="caption" color="text.secondary">Last changed {fmtDateTime(row.updated_at)}</Typography>
        <TextField fullWidth multiline minRows={6} value={text} onChange={(e) => setText(e.target.value)} sx={{ mt: 2 }}
          inputProps={{ className: 'mono', spellCheck: false, 'aria-label': `${row.key} JSON` }} error={!!parseError}
          helperText={parseError ?? 'JSON. Omitted keys fall back to defaults. Every change is audit-logged.'} />
        {save.error && <Alert severity="error" sx={{ mt: 1 }}>{errorMessage(save.error)}</Alert>}
        {save.isSuccess && <Alert severity="success" sx={{ mt: 1 }}>Saved. New reports use the updated settings.</Alert>}
        <Stack direction="row" spacing={1} sx={{ mt: 1.5 }}>
          <Button variant="contained" onClick={submit} disabled={save.isPending}>Save</Button>
          <Button onClick={() => setText(JSON.stringify(row.value, null, 2))}>Reset</Button>
        </Stack>
      </CardContent>
    </Card>
  );
}

export default function SystemConfig() {
  const q = useQuery({ queryKey: ['config'], queryFn: () => api.get<ConfigRow[]>('/admin/config') });
  return (
    <>
      <PageHeader title="System configuration" subtitle="Severity engine, duplicate detection and anonymous reporting." />
      {q.error ? <ErrorState error={q.error} /> : !q.data ? <ListSkeleton /> : (
        <Stack spacing={2}>{q.data.map((row) => <ConfigEditor key={row.key} row={row} />)}</Stack>
      )}
    </>
  );
}
