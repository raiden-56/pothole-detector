import { Alert, Box, Card, FormControlLabel, Switch, Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  Typography } from '@mui/material';
import { CircleMarker, Popup } from 'react-leaflet';

import { usePredictive } from '@/api/queries';
import { setShowDemo, useAppDispatch, useAppSelector } from '@/app/store';
import { MapBase } from '@/components/map/MapBase';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { fmtDate } from '@/utils/format';

export default function Insights() {
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const dispatch = useAppDispatch();
  const q = usePredictive({ include_demo: showDemo });
  const d = q.data;
  const max = Math.max(1, ...(d?.hotspots.map((h) => h.priority_score) ?? [1]));
  return (
    <>
      <PageHeader title="Predictive maintenance" subtitle="Where to inspect next, based on report history."
        actions={<FormControlLabel control={<Switch checked={showDemo} onChange={(e) => dispatch(setShowDemo(e.target.checked))} />}
          label="Demo data" />} />
      {q.error ? <ErrorState error={q.error} /> : !d ? <ListSkeleton /> : (
        <>
          <Alert severity="info" variant="outlined" sx={{ mb: 2 }}>
            <b>Heuristic ranking, not a trained forecast.</b> {d.description} Analysed {d.data_sufficiency.reports_analysed} reports
            over {d.data_sufficiency.history_months} months.{d.data_sufficiency.note && ` ${d.data_sufficiency.note}`}
          </Alert>
          {!d.hotspots.length ? <EmptyState title="Not enough history yet" /> : (
            <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', xl: '1fr 1fr' } }}>
              <MapBase height={460} center={[d.hotspots[0].latitude, d.hotspots[0].longitude]} zoom={12}>
                {d.hotspots.map((h, i) => (
                  <CircleMarker key={h.key} center={[h.latitude, h.longitude]} radius={6 + 14 * (h.priority_score / max)}
                    pathOptions={{ color: '#B5651A', fillColor: '#D9822B', fillOpacity: 0.35 + 0.5 * (h.priority_score / max), weight: 1.5 }}>
                    <Popup><b>#{i + 1} {h.label}</b><br />{h.reports} reports · {h.open} open<br />{h.recommendation}</Popup>
                  </CircleMarker>
                ))}
              </MapBase>
              <Card>
                <TableContainer sx={{ maxHeight: 460 }}>
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell>#</TableCell><TableCell>Location</TableCell><TableCell align="right">Reports</TableCell>
                        <TableCell align="right">Repeat after repair</TableCell><TableCell align="right">Trend / mo</TableCell>
                        <TableCell align="right">Priority</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {d.hotspots.map((h, i) => (
                        <TableRow key={h.key}>
                          <TableCell>{i + 1}</TableCell>
                          <TableCell>
                            <Typography variant="body2">{h.label}</Typography>
                            <Typography variant="caption" color="text.secondary">{h.recommendation} Last: {fmtDate(h.last_reported)}</Typography>
                          </TableCell>
                          <TableCell align="right">{h.reports} ({h.open} open)</TableCell>
                          <TableCell align="right">{h.repeat_after_repair}</TableCell>
                          <TableCell align="right">{h.trend_per_month ?? '—'}</TableCell>
                          <TableCell align="right"><b>{h.priority_score}</b></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </Card>
            </Box>
          )}
        </>
      )}
    </>
  );
}
