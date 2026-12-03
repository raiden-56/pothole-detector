import { Chip } from '@mui/material';

import { useCities } from '@/api/queries';
import type { Department } from '@/api/types';
import { CrudPage } from '@/components/CrudPage';

export default function Departments() {
  const { data: cities } = useCities();
  const cityName = (id: number) => cities?.find((c) => c.id === id)?.name ?? `#${id}`;
  return (
    <CrudPage<Department>
      title="Departments" subtitle="New reports go to the first active department of their city; admins can reassign."
      endpoint="/admin/departments" queryKey="departments" defaults={{ is_active: true }}
      columns={[
        { label: 'Name', render: (d) => d.name },
        { label: 'City', render: (d) => cityName(d.city_id) },
        { label: 'Contact', render: (d) => d.contact_email ?? '—' },
        { label: 'Status', render: (d) => <Chip size="small" label={d.is_active ? 'Active' : 'Inactive'} /> },
      ]}
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'city_id', label: 'City', type: 'select', required: true,
          options: (cities ?? []).map((c) => ({ value: c.id, label: c.name })) },
        { key: 'contact_email', label: 'Contact email' },
        { key: 'contact_phone', label: 'Contact phone' },
        { key: 'is_active', label: 'Active', type: 'boolean' },
      ]}
    />
  );
}
