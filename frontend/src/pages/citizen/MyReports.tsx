import { Button, Pagination, Stack } from '@mui/material';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useReports } from '@/api/queries';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { PageHeader } from '@/components/PageHeader';
import { ReportCard } from '@/components/ReportCard';
import { type ReportFilterValues, ReportFilters, toQuery } from '@/components/ReportFilters';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';

export default function MyReports() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const [filters, setFilters] = useState<ReportFilterValues>({});
  const [page, setPage] = useState(1);
  const q = useReports({ ...toQuery(filters, showDemo), mine: true, page, page_size: 10 });
  return (
    <>
      <PageHeader title="My reports" actions={<Button variant="contained" component={Link} to="/app/report/new">New report</Button>} />
      <ReportFilters value={filters} onChange={(v) => { setFilters(v); setPage(1); }} showDemo={showDemo}
        onShowDemo={(v) => dispatch(setShowDemo(v))} />
      {q.error ? <ErrorState error={q.error} onRetry={q.refetch} /> : q.isLoading ? <ListSkeleton /> : !q.data?.items.length ? (
        <EmptyState title="No reports match" description="Try clearing the filters." />
      ) : (
        <>
          <Stack spacing={1.5}>
            {q.data.items.map((r) => <ReportCard key={r.id} report={r} to={`/app/reports/${r.id}`} />)}
          </Stack>
          {q.data.total > q.data.page_size && (
            <Pagination sx={{ mt: 3 }} page={page} onChange={(_, p) => setPage(p)}
              count={Math.ceil(q.data.total / q.data.page_size)} />
          )}
        </>
      )}
    </>
  );
}
