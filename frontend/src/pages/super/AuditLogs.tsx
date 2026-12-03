import { Card, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TablePagination, TableRow, TextField,
  Typography } from '@mui/material';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { api } from '@/api/client';
import type { Page } from '@/api/types';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { fmtDateTime } from '@/utils/format';

interface Audit { id: number; actor_id: number | null; action: string; entity_type: string; entity_id: string | null;
  details: Record<string, unknown>; request_id: string | null; created_at: string }

export default function AuditLogs() {
  const [action, setAction] = useState('');
  const [entity, setEntity] = useState('');
  const [page, setPage] = useState(0);
  const q = useQuery({
    queryKey: ['audit', action, entity, page],
    queryFn: () => api.get<Page<Audit>>('/admin/audit-logs', { action, entity_type: entity, page: page + 1, page_size: 50 }),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <PageHeader title="Audit logs" subtitle="Every login, admin action and status change." />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField label="Action starts with" placeholder="report." value={action} onChange={(e) => { setAction(e.target.value); setPage(0); }} />
        <TextField label="Entity type" placeholder="report" value={entity} onChange={(e) => { setEntity(e.target.value); setPage(0); }} />
      </Stack>
      {q.error ? <ErrorState error={q.error} /> : !q.data ? <ListSkeleton /> : !q.data.items.length ? <EmptyState title="No entries" /> : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead><TableRow><TableCell>When</TableCell><TableCell>Actor</TableCell><TableCell>Action</TableCell>
                <TableCell>Entity</TableCell><TableCell>Details</TableCell></TableRow></TableHead>
              <TableBody>
                {q.data.items.map((a) => (
                  <TableRow key={a.id}>
                    <TableCell sx={{ whiteSpace: 'nowrap' }}>{fmtDateTime(a.created_at)}</TableCell>
                    <TableCell>{a.actor_id ? `user #${a.actor_id}` : 'anonymous'}</TableCell>
                    <TableCell className="mono">{a.action}</TableCell>
                    <TableCell>{a.entity_type}{a.entity_id && ` #${a.entity_id}`}</TableCell>
                    <TableCell sx={{ maxWidth: 380 }}>
                      <Typography variant="caption" className="mono" sx={{ wordBreak: 'break-all' }}>
                        {JSON.stringify(a.details).slice(0, 240)}
                      </Typography>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination component="div" count={q.data.total} page={page} rowsPerPage={50} rowsPerPageOptions={[50]}
            onPageChange={(_, p) => setPage(p)} />
        </Card>
      )}
    </>
  );
}
