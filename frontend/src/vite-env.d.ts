/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_MAP_TILE_URL?: string;
  readonly VITE_MAP_ATTRIBUTION?: string;
  readonly VITE_DEFAULT_CENTER?: string; // "lat,lon"
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare module 'leaflet.heat';
