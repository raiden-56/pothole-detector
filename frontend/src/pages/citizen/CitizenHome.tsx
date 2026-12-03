import AddAPhotoOutlinedIcon from '@mui/icons-material/AddAPhotoOutlined';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import VideocamOutlinedIcon from '@mui/icons-material/VideocamOutlined';
import { Box, Button, Card, CardActionArea, CardContent, Stack, Typography } from '@mui/material';
import { Link } from 'react-router-dom';

import { useMyStats, useReports } from '@/api/queries';
import { useAppSelector } from '@/app/store';
import { PageHeader } from '@/components/PageHeader';
import { ReportCard } from '@/components/ReportCard';
import { CardsSkeleton, EmptyState, ErrorState, ListSkeleton, StatCard } from '@/components/States';

const ACTIONS = [
  { to: '/app/report/new', icon: <AddAPhotoOutlinedIcon />, title: 'Report damage', text: 'Photo or video with GPS' },
  { to: '/app/live', icon: <VideocamOutlinedIcon />, title: 'Live camera', text: 'Point, detect, capture' },
  { to: '/app/nearby', icon: <MapOutlinedIcon />, title: 'Nearby damage', text: 'What has been reported around you' },
];

export default function CitizenHome() {
  const user = useAppSelector((s) => s.auth.user);
  const stats = useMyStats();
  const recent = useReports({ mine: true, page_size: 5, include_demo: true });
  const s = stats.data?.by_status ?? {};
  const open = (stats.data?.total ?? 0) - (s.repaired ?? 0) - (s.rejected ?? 0);
  return (
    <>
      <PageHeader title={`Hello, ${user?.full_name.split(' ')[0] ?? ''}`} subtitle="Thanks for helping keep roads safe." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' }, mb: 3 }}>
        {ACTIONS.map((a) => (
          <Card key={a.to}>
            <CardActionArea component={Link} to={a.to}>
              <CardContent>
                <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
                  <Box sx={{ color: 'secondary.main' }}>{a.icon}</Box>
                  <Box>
                    <Typography variant="h6">{a.title}</Typography>
                    <Typography variant="body2" color="text.secondary">{a.text}</Typography>
                  </Box>
                </Stack>
              </CardContent>
            </CardActionArea>
          </Card>
        ))}
      </Box>
      {stats.isLoading ? <CardsSkeleton count={3} /> : (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(3, 1fr)' }, mb: 3 }}>
          <StatCard label="Reports submitted" value={stats.data?.total ?? 0} />
          <StatCard label="Open" value={open} tone="warning" />
          <StatCard label="Repaired" value={s.repaired ?? 0} tone="success" />
        </Box>
      )}
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1.5 }}>
        <Typography variant="h4" component="h2">Recent reports</Typography>
        <Button component={Link} to="/app/reports">See all</Button>
      </Stack>
      {recent.error ? <ErrorState error={recent.error} onRetry={recent.refetch} /> : recent.isLoading ? <ListSkeleton rows={3} /> :
        !recent.data?.items.length ? (
          <EmptyState title="No reports yet" description="Spotted a pothole? Report it in under a minute."
            action={<Button variant="contained" component={Link} to="/app/report/new">Report damage</Button>} />
        ) : (
          <Stack spacing={1.5}>
            {recent.data.items.map((r) => <ReportCard key={r.id} report={r} to={`/app/reports/${r.id}`} />)}
          </Stack>
        )}
    </>
  );
}
