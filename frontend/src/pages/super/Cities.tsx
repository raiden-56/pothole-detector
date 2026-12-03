import { Chip } from '@mui/material';

import type { City } from '@/api/types';
import { CrudPage } from '@/components/CrudPage';

export default function Cities() {
  return (
    <CrudPage<City>
      title="Cities" subtitle="Reports are routed to the nearest active city whose service radius contains them."
      endpoint="/admin/cities" queryKey="cities"
      defaults={{ country: 'India', radius_km: 30, is_active: true }}
      columns={[
        { label: 'Name', render: (c) => c.name },
        { label: 'State', render: (c) => c.state ?? '—' },
        { label: 'Centre', render: (c) => `${c.center_lat.toFixed(4)}, ${c.center_lon.toFixed(4)}` },
        { label: 'Radius', render: (c) => `${c.radius_km} km`, align: 'right' },
        { label: 'Status', render: (c) => <Chip size="small" label={c.is_active ? 'Active' : 'Inactive'} /> },
      ]}
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'state', label: 'State' },
        { key: 'country', label: 'Country' },
        { key: 'center_lat', label: 'Centre latitude', type: 'number', required: true },
        { key: 'center_lon', label: 'Centre longitude', type: 'number', required: true },
        { key: 'radius_km', label: 'Service radius (km)', type: 'number' },
        { key: 'is_active', label: 'Active', type: 'boolean' },
      ]}
    />
  );
}
