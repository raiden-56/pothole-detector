import 'leaflet/dist/leaflet.css';

import { Box } from '@mui/material';
import L from 'leaflet';
import 'leaflet.heat';
import { type ReactNode, useEffect } from 'react';
import { CircleMarker, MapContainer, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import { Link as RouterLink } from 'react-router-dom';

import type { GeoFeature } from '@/api/types';
import { DEFAULT_CENTER } from '@/hooks/useGeolocation';
import { severityColor } from '@/theme/theme';
import { categoryLabel, fmtDate, STATUS_LABEL } from '@/utils/format';

// Tile server must comply with its usage policy. Default: OSM (fine for development / low traffic).
const TILE_URL = import.meta.env.VITE_MAP_TILE_URL ?? 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTRIBUTION = import.meta.env.VITE_MAP_ATTRIBUTION ??
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

export function MapBase({ center, zoom = 12, height = 480, children }: {
  center?: [number, number]; zoom?: number; height?: number | string; children?: ReactNode;
}) {
  return (
    <Box sx={{ height, borderRadius: 2, overflow: 'hidden', border: 1, borderColor: 'divider',
      '& .leaflet-container': { height: '100%', fontFamily: 'inherit' } }}>
      <MapContainer center={center ?? DEFAULT_CENTER} zoom={zoom} scrollWheelZoom>
        <TileLayer url={TILE_URL} attribution={ATTRIBUTION} maxZoom={19} />
        {children}
      </MapContainer>
    </Box>
  );
}

const SEV_RADIUS: Record<string, number> = { critical: 11, high: 9, medium: 7, low: 6 };

export function ReportMarkers({ features, linkPrefix }: { features: GeoFeature[]; linkPrefix?: string }) {
  return (
    <>
      {features.map((f) => {
        const p = f.properties;
        const [lon, lat] = f.geometry.coordinates;
        const color = p.severity ? severityColor[p.severity] : '#7A7A72';
        const closed = p.status === 'repaired' || p.status === 'rejected';
        return (
          <CircleMarker
            key={p.id}
            center={[lat, lon]}
            radius={SEV_RADIUS[p.severity ?? 'low'] ?? 6}
            pathOptions={{ color: closed ? '#5B8C5A' : color, fillColor: closed ? '#FFFFFF' : color,
              fillOpacity: closed ? 0.6 : 0.85, weight: 2, dashArray: p.is_demo ? '3 3' : undefined }}
          >
            <Popup>
              <strong>{p.reference}</strong>{p.is_demo && ' · DEMO'}<br />
              {STATUS_LABEL[p.status]} · {p.severity ?? 'not assessed'}<br />
              {p.categories.map(categoryLabel).join(', ') || 'No detections'}<br />
              {fmtDate(p.created_at)}{p.distance_m != null && ` · ${Math.round(p.distance_m)} m away`}
              {linkPrefix && (<><br /><RouterLink to={`${linkPrefix}/${p.id}`}>Open report →</RouterLink></>)}
            </Popup>
          </CircleMarker>
        );
      })}
    </>
  );
}

export function HeatLayer({ points }: { points: [number, number, number][] }) {
  const map = useMap();
  useEffect(() => {
    // leaflet.heat registers L.heatLayer
    const layer = (L as unknown as { heatLayer: (p: unknown, o: unknown) => L.Layer }).heatLayer(points, {
      radius: 22, blur: 18, maxZoom: 16, minOpacity: 0.3,
      gradient: { 0.2: '#5B8C5A', 0.5: '#C9A227', 0.75: '#D9822B', 1: '#B42318' },
    });
    layer.addTo(map);
    return () => {
      map.removeLayer(layer);
    };
  }, [map, points]);
  return null;
}

export function FitToFeatures({ features }: { features: GeoFeature[] }) {
  const map = useMap();
  useEffect(() => {
    if (!features.length) return;
    const bounds = L.latLngBounds(features.map((f) => [f.geometry.coordinates[1], f.geometry.coordinates[0]]));
    map.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
  }, [map, features]);
  return null;
}

export function ClickToPick({ onPick }: { onPick: (lat: number, lon: number) => void }) {
  useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  return null;
}

export function Recenter({ center }: { center: [number, number] }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, Math.max(map.getZoom(), 15));
  }, [map, center]);
  return null;
}

export function PointMarker({ lat, lon, label }: { lat: number; lon: number; label?: string }) {
  return (
    <CircleMarker center={[lat, lon]} radius={9} pathOptions={{ color: '#2B2F33', fillColor: '#D9822B', fillOpacity: 1 }}>
      {label && <Popup>{label}</Popup>}
    </CircleMarker>
  );
}
