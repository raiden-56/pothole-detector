import { Alert, Box, Card, CardContent, Slider, Stack, Typography } from '@mui/material';
import { useState } from 'react';

import { useNearby } from '@/api/queries';
import { useAppSelector } from '@/app/store';
import { SeverityChip, StatusChip } from '@/components/Chips';
import { MapBase, PointMarker, Recenter, ReportMarkers } from '@/components/map/MapBase';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { DEFAULT_CENTER, useGeolocation } from '@/hooks/useGeolocation';
import { categoryLabel } from '@/utils/format';

export default function NearbyMap() {
  const geo = useGeolocation(true);
  const showDemo = useAppSelector((s) => s.ui.showDemo);
  const [radius, setRadius] = useState(1500);
  const lat = geo.lat ?? (geo.error ? DEFAULT_CENTER[0] : undefined);
  const lon = geo.lon ?? (geo.error ? DEFAULT_CENTER[1] : undefined);
  const q = useNearby(lat, lon, radius, showDemo);
  const features = q.data?.features ?? [];
  return (
    <>
      <PageHeader title="Nearby damage" subtitle="Reported damage around you (photos of other citizens are not shown)." />
      {geo.error && <Alert severity="info" sx={{ mb: 2 }}>{geo.error} Showing the default city centre.</Alert>}
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
        <Box sx={{ flex: 2 }}>
          <MapBase center={lat !== undefined ? [lat, lon!] : DEFAULT_CENTER} zoom={14} height={520}>
            {lat !== undefined && <PointMarker lat={lat} lon={lon!} label="You are here" />}
            {lat !== undefined && <Recenter center={[lat, lon!]} />}
            <ReportMarkers features={features} />
          </MapBase>
        </Box>
        <Card sx={{ flex: 1, minWidth: 280 }}>
          <CardContent>
            <Typography gutterBottom>Radius: <b>{(radius / 1000).toFixed(1)} km</b></Typography>
            <Slider min={250} max={10000} step={250} value={radius} onChange={(_, v) => setRadius(v as number)}
              aria-label="Search radius" />
            {q.error ? <ErrorState error={q.error} /> : q.isLoading || lat === undefined ? <ListSkeleton rows={4} /> :
              !features.length ? <EmptyState title="Nothing reported nearby" /> : (
                <Stack spacing={1} sx={{ maxHeight: 400, overflowY: 'auto' }}>
                  {features.map((f) => (
                    <Box key={f.properties.id} sx={{ p: 1.25, borderRadius: 2, border: 1, borderColor: 'divider' }}>
                      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 0.5 }}>
                        <Typography variant="body2" sx={{ fontWeight: 600 }}>{Math.round(f.properties.distance_m ?? 0)} m</Typography>
                        <StatusChip status={f.properties.status} />
                        <SeverityChip severity={f.properties.severity} />
                      </Stack>
                      <Typography variant="caption" color="text.secondary">
                        {f.properties.categories.map(categoryLabel).join(', ') || 'Awaiting assessment'}
                        {f.properties.is_demo && ' · demo'}
                      </Typography>
                    </Box>
                  ))}
                </Stack>
              )}
          </CardContent>
        </Card>
      </Stack>
    </>
  );
}
