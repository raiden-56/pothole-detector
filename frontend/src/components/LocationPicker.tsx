import GpsFixedIcon from '@mui/icons-material/GpsFixed';
import { Alert, Box, Button, Chip, Stack, Typography } from '@mui/material';

import { DEFAULT_CENTER, type GeoState } from '@/hooks/useGeolocation';
import { fmtCoord } from '@/utils/format';
import { ClickToPick, MapBase, PointMarker, Recenter } from './map/MapBase';

export interface PickedLocation { lat?: number; lon?: number; accuracy?: number; source: 'gps' | 'manual' }

export function LocationPicker({ geo, value, onChange, onLocate }: {
  geo: GeoState; value: PickedLocation; onChange: (v: PickedLocation) => void; onLocate: () => void;
}) {
  const has = value.lat !== undefined && value.lon !== undefined;
  const center: [number, number] = has ? [value.lat!, value.lon!] : DEFAULT_CENTER;
  return (
    <Box>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 1, mb: 1 }}>
        <Button size="small" variant="outlined" startIcon={<GpsFixedIcon />} onClick={onLocate} disabled={geo.loading}>
          {geo.loading ? 'Locating…' : 'Use my GPS'}
        </Button>
        {has && (
          <Chip size="small" label={`${value.source === 'gps' ? 'GPS' : 'Map pin'} · ${fmtCoord(value.lat, value.lon)}${
            value.accuracy ? ` · ±${Math.round(value.accuracy)} m` : ''}`} />
        )}
      </Stack>
      {geo.error && !has && <Alert severity="info" sx={{ mb: 1 }}>{geo.error}</Alert>}
      {value.accuracy && value.accuracy > 50 && (
        <Alert severity="warning" sx={{ mb: 1 }}>GPS accuracy is low (±{Math.round(value.accuracy)} m). Tap the exact spot on the map.</Alert>
      )}
      <MapBase center={center} zoom={has ? 16 : 12} height={280}>
        <ClickToPick onPick={(lat, lon) => onChange({ lat, lon, source: 'manual' })} />
        {has && <PointMarker lat={value.lat!} lon={value.lon!} label="Damage location" />}
        {has && <Recenter center={center} />}
      </MapBase>
      <Typography variant="caption" color="text.secondary">Tap the map to place the pin exactly on the damage.</Typography>
    </Box>
  );
}
