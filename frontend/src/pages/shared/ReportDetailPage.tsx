import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import { Box, Button, Card, CardContent, Skeleton, Stack, Tab, Tabs, Typography } from '@mui/material';
import { useMemo, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';

import { useReport } from '@/api/queries';
import { useAppSelector } from '@/app/store';
import { AiSummaryCard, ModeBanner, SeverityExplanationCard } from '@/components/AiPanels';
import { DemoChip, ModeChip, SeverityChip, StatusChip } from '@/components/Chips';
import { DetectionList } from '@/components/DetectionList';
import { DetectionViewer } from '@/components/DetectionViewer';
import { MapBase, PointMarker } from '@/components/map/MapBase';
import { PageHeader } from '@/components/PageHeader';
import { ReviewPanel } from '@/components/ReviewPanel';
import { ErrorState } from '@/components/States';
import { StatusTimeline } from '@/components/StatusTimeline';
import { fmtCoord, fmtDateTime } from '@/utils/format';

export default function ReportDetailPage() {
  const id = Number(useParams().id);
  const { data: r, isLoading, error, refetch } = useReport(id);
  const user = useAppSelector((s) => s.auth.user);
  const location = useLocation();
  const [tab, setTab] = useState(0);
  const [highlight, setHighlight] = useState<number | null>(null);
  const backTo = location.pathname.startsWith('/admin') ? '/admin/reports' : '/app/reports';

  const viewable = useMemo(() => (r?.media ?? []).filter((m) => m.kind === 'image' || m.kind === 'frame'), [r]);
  const video = r?.media.find((m) => m.kind === 'video');
  const annotated = r?.media.filter((m) => m.kind === 'annotated') ?? [];
  const taskMedia = r?.media.filter((m) => m.task_id) ?? [];

  if (error) return <ErrorState error={error} onRetry={refetch} />;
  if (isLoading || !r) {
    return (
      <Stack spacing={2}>
        <Skeleton variant="text" width={300} height={48} />
        <Skeleton variant="rounded" height={360} />
      </Stack>
    );
  }
  const processing = r.status === 'submitted' || r.status === 'ai_processing';
  const current = viewable[tab];
  return (
    <>
      <Button component={Link} to={backTo} startIcon={<ArrowBackIcon />} sx={{ mb: 1 }}>Back</Button>
      <PageHeader
        title={<span className="mono">{r.reference}</span>}
        chips={<><StatusChip status={r.status} /><SeverityChip severity={r.severity} score={r.severity_score} />
          <ModeChip mode={processing ? 'pending' : r.detection_mode} />{r.is_demo && <DemoChip />}</>}
        subtitle={`Reported ${fmtDateTime(r.created_at)}${r.is_anonymous ? ' anonymously' : ''} · ${r.source}${
          r.model_version ? ` · model ${r.model_version}` : ''}`}
      />
      <Box sx={{ mb: 2 }}>
        <ModeBanner mode={processing ? 'pending' : r.detection_mode} message={r.ai_message} isDemo={r.is_demo} />
      </Box>

      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '3fr 2fr' }, alignItems: 'start' }}>
        <Stack spacing={2}>
          {r.can_manage && user?.role !== 'citizen' && <ReviewPanel report={r} />}
          <Card>
            <CardContent>
              {video && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="subtitle2" gutterBottom>Uploaded video</Typography>
                  <video src={video.url} controls style={{ width: '100%', borderRadius: 8 }} />
                </Box>
              )}
              {viewable.length > 1 && (
                <Tabs value={tab} onChange={(_, v) => setTab(v)} variant="scrollable" sx={{ mb: 1 }}>
                  {viewable.map((m, i) => (
                    <Tab key={m.id} label={m.kind === 'frame' ? `Frame @${m.timestamp_s?.toFixed(1)}s` : `Photo ${i + 1}`} />
                  ))}
                </Tabs>
              )}
              {current ? (
                <DetectionViewer media={current} detections={r.detections} highlightId={highlight} onSelect={setHighlight} />
              ) : !video && <Typography color="text.secondary">No images attached (demo report).</Typography>}
              {annotated.length > 0 && (
                <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 1 }}>
                  AI-annotated copies: {annotated.map((a, i) => (
                    <a key={a.id} href={a.url} target="_blank" rel="noreferrer" style={{ marginRight: 8 }}>image {i + 1}</a>))}
                </Typography>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Detections ({r.detections.length})</Typography>
              <DetectionList reportId={r.id} detections={r.detections} canVerify={r.can_manage && user?.role !== 'citizen'}
                highlightId={highlight} onHighlight={setHighlight} />
            </CardContent>
          </Card>
          {taskMedia.length > 0 && (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>Repair photos</Typography>
                <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))' }}>
                  {taskMedia.map((m) => (
                    <Box key={m.id}>
                      <img src={m.url} alt={`${m.kind} repair`} style={{ width: '100%', borderRadius: 8 }} />
                      <Typography variant="caption">{m.kind}</Typography>
                    </Box>
                  ))}
                </Box>
              </CardContent>
            </Card>
          )}
        </Stack>

        <Stack spacing={2}>
          <AiSummaryCard summary={r.ai_summary} />
          <SeverityExplanationCard explanation={r.severity_explanation} />
          {r.location && (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>Location</Typography>
                <MapBase center={[r.location.latitude, r.location.longitude]} zoom={16} height={220}>
                  <PointMarker lat={r.location.latitude} lon={r.location.longitude} />
                  {r.detections.filter((d) => d.latitude != null).map((d) => (
                    <PointMarker key={d.id} lat={d.latitude!} lon={d.longitude!} label={`${d.category_name} @${d.timestamp_s}s`} />
                  ))}
                </MapBase>
                <Typography variant="body2" sx={{ mt: 1 }}>
                  {fmtCoord(r.location.latitude, r.location.longitude)} · source: {r.location.source}
                  {r.location.accuracy_m ? ` · ±${Math.round(r.location.accuracy_m)} m` : ''}
                </Typography>
              </CardContent>
            </Card>
          )}
          {r.description && (
            <Card><CardContent>
              <Typography variant="h6" gutterBottom>Citizen's description</Typography>
              <Typography>{r.description}</Typography>
            </CardContent></Card>
          )}
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Status history</Typography>
              <StatusTimeline history={r.history} />
            </CardContent>
          </Card>
        </Stack>
      </Box>
    </>
  );
}
