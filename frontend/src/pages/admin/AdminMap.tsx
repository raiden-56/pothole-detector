import { Box, Card, CardContent, Stack, Tab, Table, TableBody, TableCell, TableHead, TableRow, Tabs, Typography }
  from '@mui/material';
import { useState } from 'react';

import { useHeatmap, useMapReports, useRoadStats } from '@/api/queries';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { SeverityChip } from '@/components/Chips';
import { FitToFeatures, HeatLayer, MapBase, ReportMarkers } from '@/components/map/MapBase';
import { PageHeader } from '@/components/PageHeader';
import { type ReportFilterValues, ReportFilters, toQuery } from '@/components/ReportFilters';
import { EmptyState, ErrorState } from '@/components/States';
import { severityColor } from '@/theme/theme';

export default function AdminMap() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const [filters, setFilters] = useState<ReportFilterValues>({});
  const [view, setView] = useState<'markers' | 'heat'>('markers');
  const query = toQuery(filters, showDemo);
  delete query.q;
  const reports = useMapReports(query);
  const heat = useHeatmap(query, view === 'heat');
  const roads = useRoadStats(showDemo);
  const features = reports.data?.features ?? [];
  return (
    <>
      <PageHeader title="Damage map" subtitle={`${features.length} reports in view`} />
      <ReportFilters value={filters} onChange={setFilters} showDemo={showDemo} showSearch={false}
        onShowDemo={(v) => dispatch(setShowDemo(v))} />
      <Tabs value={view} onChange={(_, v) => setView(v)} sx={{ mb: 1 }}>
        <Tab value="markers" label="Markers" />
        <Tab value="heat" label="Heatmap" />
      </Tabs>
      {reports.error && <ErrorState error={reports.error} />}
      <MapBase height={540}>
        {view === 'markers' ? <ReportMarkers features={features} linkPrefix="/admin/reports" /> :
          heat.data && <HeatLayer points={heat.data.points} />}
        <FitToFeatures features={features} />
      </MapBase>
      <Stack direction="row" spacing={2} sx={{ mt: 1, flexWrap: 'wrap' }} aria-label="Map legend">
        {(['critical', 'high', 'medium', 'low'] as const).map((s) => (
          <Stack key={s} direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
            <Box sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: severityColor[s] }} />
            <Typography variant="caption">{s}</Typography>
          </Stack>
        ))}
        <Typography variant="caption" color="text.secondary">Hollow = repaired / closed · dashed = demo</Typography>
      </Stack>

      <Card sx={{ mt: 3 }}>
        <CardContent>
          <Typography variant="h6">Road-level statistics</Typography>
          {roads.data && !roads.data.postgis && (
            <Typography variant="body2" color="text.secondary">Road matching needs PostGIS and imported OSM roads.</Typography>
          )}
          {!roads.data?.roads.length ? <EmptyState title="No road segments matched yet"
            description="Import roads with app/scripts/import_osm_roads.py; new reports are snapped to the nearest road." /> : (
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Road</TableCell><TableCell align="right">Open</TableCell><TableCell align="right">Repaired</TableCell>
                  <TableCell align="right">Open / km</TableCell><TableCell>Worst open</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {roads.data.roads.map((r) => (
                  <TableRow key={r.road_id}>
                    <TableCell>{r.name}</TableCell><TableCell align="right">{r.open}</TableCell>
                    <TableCell align="right">{r.repaired}</TableCell><TableCell align="right">{r.open_per_km ?? '—'}</TableCell>
                    <TableCell><SeverityChip severity={(r.worst_severity as never) ?? null} /></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </>
  );
}
