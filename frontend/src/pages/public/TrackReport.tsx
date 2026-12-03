import { Box, Button, Card, CardContent, Stack, TextField, Typography } from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { api } from '@/api/client';
import type { AiSummary, DetectionMode, HistoryItem, ReportStatus, Severity } from '@/api/types';
import { AiSummaryCard, ModeBanner } from '@/components/AiPanels';
import { SeverityChip, StatusChip } from '@/components/Chips';
import { PageHeader } from '@/components/PageHeader';
import { ErrorState, ListSkeleton } from '@/components/States';
import { StatusTimeline } from '@/components/StatusTimeline';
import { PublicLayout } from '@/layouts/PublicLayout';

interface Tracked {
  reference: string; status: ReportStatus; severity: Severity | null; detection_mode: DetectionMode;
  history: HistoryItem[]; summary: AiSummary | null;
}

export default function TrackReport() {
  const [params, setParams] = useSearchParams();
  const [ref, setRef] = useState(params.get('ref') ?? '');
  const [token, setToken] = useState(params.get('token') ?? '');
  const active = params.get('ref') && params.get('token');
  const q = useQuery({
    queryKey: ['track', params.get('ref'), params.get('token')],
    queryFn: () => api.get<Tracked>(`/reports/track/${params.get('ref')}`, { token: params.get('token') }),
    enabled: !!active,
  });
  return (
    <PublicLayout>
      <Box sx={{ maxWidth: 720, mx: 'auto' }}>
        <PageHeader title="Track an anonymous report" />
        <Card sx={{ mb: 2 }}>
          <CardContent>
            <Stack component="form" direction={{ xs: 'column', sm: 'row' }} spacing={1.5}
              onSubmit={(e) => { e.preventDefault(); setParams({ ref, token }); }}>
              <TextField label="Reference" value={ref} onChange={(e) => setRef(e.target.value)} required />
              <TextField label="Tracking token" value={token} onChange={(e) => setToken(e.target.value)} required sx={{ flex: 1 }} />
              <Button type="submit" variant="contained">Check status</Button>
            </Stack>
          </CardContent>
        </Card>
        {q.isLoading && <ListSkeleton rows={3} />}
        {q.error && <ErrorState error={q.error} />}
        {q.data && (
          <Stack spacing={2}>
            <Card>
              <CardContent>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 2 }}>
                  <Typography variant="h5">{q.data.reference}</Typography>
                  <StatusChip status={q.data.status} />
                  <SeverityChip severity={q.data.severity} />
                </Stack>
                <StatusTimeline history={q.data.history} />
              </CardContent>
            </Card>
            <ModeBanner mode={q.data.detection_mode} />
            <AiSummaryCard summary={q.data.summary} />
          </Stack>
        )}
      </Box>
    </PublicLayout>
  );
}
