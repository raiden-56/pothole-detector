import AddIcon from '@mui/icons-material/Add';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import { Alert, Button, Card, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel,
  IconButton, MenuItem, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField,
  Tooltip } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type ReactNode, useState } from 'react';

import { api, errorMessage } from '@/api/client';
import { PageHeader } from './PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from './States';

export interface Field<T> {
  key: keyof T & string;
  label: string;
  type?: 'text' | 'number' | 'boolean' | 'select' | 'list' | 'color';
  options?: { value: string | number; label: string }[];
  required?: boolean;
  readOnlyOnEdit?: boolean;
  helper?: string;
}

export interface Column<T> { label: string; render: (row: T) => ReactNode; align?: 'right' | 'left' }

/** Generic list + create/edit dialog for simple admin entities (cities, departments, categories…). */
export function CrudPage<T extends { id: number }>({ title, subtitle, endpoint, queryKey, columns, fields,
  defaults, canEdit = true }: {
  title: string; subtitle?: string; endpoint: string; queryKey: string; columns: Column<T>[]; fields: Field<T>[];
  defaults: Partial<T>; canEdit?: boolean;
}) {
  const qc = useQueryClient();
  const { data, isLoading, error, refetch } = useQuery({ queryKey: [queryKey], queryFn: () => api.get<T[]>(endpoint) });
  const [editing, setEditing] = useState<Partial<T> | null>(null);
  const save = useMutation({
    mutationFn: (row: Partial<T>) => {
      const body = { ...row } as Record<string, unknown>;
      delete body.id;
      delete body.created_at;
      return row.id ? api.put(`${endpoint}/${row.id}`, body) : api.post(endpoint, body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: [queryKey] });
      setEditing(null);
    },
  });

  const set = (k: string, v: unknown) => setEditing((e) => ({ ...(e ?? {}), [k]: v }) as Partial<T>);

  return (
    <>
      <PageHeader title={title} subtitle={subtitle} actions={canEdit && (
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => { save.reset(); setEditing({ ...defaults }); }}>
          Add
        </Button>
      )} />
      {error ? <ErrorState error={error} onRetry={refetch} /> : isLoading ? <ListSkeleton /> : !data?.length ? (
        <EmptyState title={`No ${title.toLowerCase()} yet`} />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  {columns.map((c) => <TableCell key={c.label} align={c.align}>{c.label}</TableCell>)}
                  {canEdit && <TableCell width={56} />}
                </TableRow>
              </TableHead>
              <TableBody>
                {data.map((row) => (
                  <TableRow key={row.id} hover>
                    {columns.map((c) => <TableCell key={c.label} align={c.align}>{c.render(row)}</TableCell>)}
                    {canEdit && (
                      <TableCell>
                        <Tooltip title="Edit">
                          <IconButton size="small" aria-label="Edit" onClick={() => { save.reset(); setEditing(row); }}>
                            <EditOutlinedIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </TableCell>
                    )}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Card>
      )}

      <Dialog open={!!editing} onClose={() => setEditing(null)} fullWidth maxWidth="sm">
        <DialogTitle>{editing?.id ? 'Edit' : 'Add'} {title.replace(/s$/, '').toLowerCase()}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }} component="form" id="crud-form"
            onSubmit={(e) => { e.preventDefault(); if (editing) save.mutate(editing); }}>
            {save.error && <Alert severity="error">{errorMessage(save.error)}</Alert>}
            {fields.map((f) => {
              const value = (editing as Record<string, unknown> | null)?.[f.key];
              const disabled = !!(editing?.id && f.readOnlyOnEdit);
              if (f.type === 'boolean') {
                return (
                  <FormControlLabel key={f.key} label={f.label}
                    control={<Checkbox checked={!!value} onChange={(e) => set(f.key, e.target.checked)} />} />
                );
              }
              return (
                <TextField
                  key={f.key} label={f.label} required={f.required} disabled={disabled} helperText={f.helper}
                  select={f.type === 'select'} type={f.type === 'number' ? 'number' : f.type === 'color' ? 'color' : 'text'}
                  value={f.type === 'list' ? ((value as string[] | undefined) ?? []).join(', ') : (value ?? '')}
                  inputProps={f.type === 'number' ? { step: 'any' } : undefined}
                  onChange={(e) => {
                    const raw = e.target.value;
                    if (f.type === 'number') set(f.key, raw === '' ? undefined : Number(raw));
                    else if (f.type === 'list') set(f.key, raw.split(',').map((s) => s.trim()).filter(Boolean));
                    else if (f.type === 'select') set(f.key, typeof f.options?.[0]?.value === 'number' ? Number(raw) : raw);
                    else set(f.key, raw);
                  }}
                >
                  {f.options?.map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
                </TextField>
              );
            })}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditing(null)}>Cancel</Button>
          <Button type="submit" form="crud-form" variant="contained" disabled={save.isPending}>Save</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
