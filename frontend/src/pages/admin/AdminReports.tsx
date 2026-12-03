import FileDownloadOutlinedIcon from '@mui/icons-material/FileDownloadOutlined';
import { Alert, Button, Card, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TablePagination, TableRow,
  TableSortLabel, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { downloadFile, errorMessage } from '@/api/client';
import { useReports } from '@/api/queries';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { DemoChip, ModeChip, SeverityChip, StatusChip } from '@/components/Chips';
import { PageHeader } from '@/components/PageHeader';
import { type ReportFilterValues, ReportFilters, toQuery } from '@/components/ReportFilters';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { categoryLabel, fmtDateTime } from '@/utils/format';

export default function AdminReports() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const [filters, setFilters] = useState<ReportFilterValues>({ status: 'under_review' });
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);
  const [sort, setSort] = useState<'created_at' | 'severity_score'>('created_at');
  const [exportError, setExportError] = useState<string | null>(null);
  const query = toQuery(filters, showDemo);
  const q = useReports({ ...query, page: page + 1, page_size: pageSize, sort, order: 'desc' });

  const exportAs = async (fmt: 'csv' | 'geojson') => {
    setExportError(null);
    try {
      await downloadFile(`/reports/export.${fmt}`, `smartroad-reports.${fmt}`, query);
    } catch (e) {
      setExportError(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader title="Reports" subtitle="Review AI detections, verify damage and assign maintenance."
        actions={<>
          <Button startIcon={<FileDownloadOutlinedIcon />} onClick={() => exportAs('csv')}>CSV</Button>
          <Button startIcon={<FileDownloadOutlinedIcon />} onClick={() => exportAs('geojson')}>GeoJSON</Button>
        </>} />
      <ReportFilters value={filters} onChange={(v) => { setFilters(v); setPage(0); }} showDemo={showDemo}
        onShowDemo={(v) => dispatch(setShowDemo(v))} />
      {exportError && <Alert severity="error" sx={{ mb: 2 }}>{exportError}</Alert>}
      {q.error ? <ErrorState error={q.error} onRetry={q.refetch} /> : q.isLoading ? <ListSkeleton /> : !q.data?.items.length ? (
        <EmptyState title="No reports match these filters" description="Clear the status filter to see every report." />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Reference</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>
                    <TableSortLabel active={sort === 'severity_score'} direction="desc" onClick={() => setSort('severity_score')}>
                      Severity
                    </TableSortLabel>
                  </TableCell>
                  <TableCell>Damage</TableCell>
                  <TableCell>AI</TableCell>
                  <TableCell>
                    <TableSortLabel active={sort === 'created_at'} direction="desc" onClick={() => setSort('created_at')}>
                      Reported
                    </TableSortLabel>
                  </TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {q.data.items.map((r) => (
                  <TableRow key={r.id} hover sx={{ cursor: 'pointer' }} onClick={() => navigate(`/admin/reports/${r.id}`)}
                    tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && navigate(`/admin/reports/${r.id}`)}>
                    <TableCell>
                      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                        <Typography variant="body2" className="mono">{r.reference}</Typography>
                        {r.is_demo && <DemoChip />}
                      </Stack>
                    </TableCell>
                    <TableCell><StatusChip status={r.status} /></TableCell>
                    <TableCell><SeverityChip severity={r.severity} score={r.severity_score} /></TableCell>
                    <TableCell sx={{ maxWidth: 260 }}>
                      <Typography variant="body2" noWrap>{r.categories.map(categoryLabel).join(', ') || '—'}</Typography>
                    </TableCell>
                    <TableCell><ModeChip mode={r.detection_mode} /></TableCell>
                    <TableCell>{fmtDateTime(r.created_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination component="div" count={q.data.total} page={page} rowsPerPage={pageSize}
            onPageChange={(_, p) => setPage(p)} rowsPerPageOptions={[10, 20, 50, 100]}
            onRowsPerPageChange={(e) => { setPageSize(Number(e.target.value)); setPage(0); }} />
        </Card>
      )}
    </>
  );
}
