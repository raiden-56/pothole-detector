import { Box, Chip, Stack } from '@mui/material';

import type { Category } from '@/api/types';
import { CrudPage } from '@/components/CrudPage';

export default function Categories() {
  return (
    <CrudPage<Category>
      title="Damage categories"
      subtitle="Model class names are mapped to categories through the code and aliases. Weight feeds the severity engine."
      endpoint="/admin/categories" queryKey="categories-admin"
      defaults={{ severity_weight: 0.5, color: '#D9822B', is_active: true, model_aliases: [], description: '' }}
      columns={[
        { label: 'Category', render: (c) => (
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <Box sx={{ width: 12, height: 12, borderRadius: '3px', bgcolor: c.color }} /><span>{c.name}</span>
          </Stack>) },
        { label: 'Code', render: (c) => <span className="mono">{c.code}</span> },
        { label: 'Model aliases', render: (c) => c.model_aliases.join(', ') },
        { label: 'Severity weight', render: (c) => c.severity_weight, align: 'right' },
        { label: 'Status', render: (c) => <Chip size="small" label={c.is_active ? 'Active' : 'Inactive'} /> },
      ]}
      fields={[
        { key: 'code', label: 'Code (immutable)', required: true, readOnlyOnEdit: true, helper: 'lowercase_with_underscores' },
        { key: 'name', label: 'Name', required: true },
        { key: 'description', label: 'Description' },
        { key: 'severity_weight', label: 'Severity weight (0–2)', type: 'number' },
        { key: 'model_aliases', label: 'Model class aliases', type: 'list', helper: 'Comma separated, e.g. D40, potholes' },
        { key: 'color', label: 'Colour', type: 'color' },
        { key: 'is_active', label: 'Active', type: 'boolean' },
      ]}
    />
  );
}
