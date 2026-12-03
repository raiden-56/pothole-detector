import { useCallback, useEffect, useState } from 'react';

export interface GeoState {
  lat?: number;
  lon?: number;
  accuracy?: number;
  error?: string;
  loading: boolean;
}

/** Browser GPS with high accuracy; never throws, always resolves to a state the UI can show. */
export function useGeolocation(auto = true) {
  const [state, setState] = useState<GeoState>({ loading: auto });

  const locate = useCallback(() => {
    if (!('geolocation' in navigator)) {
      setState({ loading: false, error: 'This browser does not support location.' });
      return;
    }
    setState((s) => ({ ...s, loading: true, error: undefined }));
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        setState({ lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy, loading: false }),
      (err) =>
        setState({
          loading: false,
          error:
            err.code === err.PERMISSION_DENIED
              ? 'Location permission denied. Pick the spot on the map instead.'
              : 'Could not get your location. Pick the spot on the map instead.',
        }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 },
    );
  }, []);

  useEffect(() => {
    if (auto) locate();
  }, [auto, locate]);

  return { ...state, locate, setManual: (lat: number, lon: number) => setState({ lat, lon, loading: false }) };
}

export const DEFAULT_CENTER: [number, number] = (() => {
  const raw = import.meta.env.VITE_DEFAULT_CENTER;
  if (raw) {
    const [a, b] = raw.split(',').map(Number);
    if (Number.isFinite(a) && Number.isFinite(b)) return [a, b];
  }
  return [12.9716, 77.5946];
})();
