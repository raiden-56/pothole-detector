import AddIcon from '@mui/icons-material/Add';
import { Alert, Button, Card, Chip, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, Switch, Table,
  TableBody, TableCell, TableContainer, TableHead, TablePagination, TableRow, TextField } from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { api, errorMessage } from '@/api/client';
import { useDepartments, useUsers } from '@/api/queries';
import type { Role, User } from '@/api/types';
import { useAppSelector } from '@/app/store';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { fmtDate } from '@/utils/format';

const ROLES: { value: Role; label: string }[] = [
  { value: 'citizen', label: 'Citizen' }, { value: 'dept_admin', label: 'Department admin' },
  { value: 'super_admin', label: 'Super admin' },
];

export default function Users() {
  const qc = useQueryClient();
  const me = useAppSelector((s) => s.auth.user);
  const [q, setQ] = useState('');
  const [role, setRole] = useState('');
  const [page, setPage] = useState(0);
  const users = useUsers({ q, role, page: page + 1, page_size: 25 });
  const depts = useDepartments();
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'dept_admin', department_id: '' as number | '' });
  const refresh = () => qc.invalidateQueries({ queryKey: ['users'] });
  const create = useMutation({
    mutationFn: () => api.post('/users', { ...form, department_id: form.department_id || null }),
    onSuccess: () => { refresh(); setCreating(false); },
  });
  const patch = useMutation({
    mutationFn: ({ id, body }: { id: number; body: Partial<User> }) => api.patch(`/users/${id}`, body),
    onSuccess: refresh,
  });
  const deptName = (id: number | null) => (id ? depts.data?.find((d) => d.id === id)?.name ?? `#${id}` : '—');

  return (
    <>
      <PageHeader title="Users" subtitle="Create department admins and manage access."
        actions={<Button variant="contained" startIcon={<AddIcon />} onClick={() => { create.reset(); setCreating(true); }}>Add admin user</Button>} />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField label="Search name or email" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} />
        <TextField select label="Role" value={role} onChange={(e) => setRole(e.target.value)} sx={{ minWidth: 180 }}>
          <MenuItem value="">All roles</MenuItem>
          {ROLES.map((r) => <MenuItem key={r.value} value={r.value}>{r.label}</MenuItem>)}
        </TextField>
      </Stack>
      {patch.error && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(patch.error)}</Alert>}
      {users.error ? <ErrorState error={users.error} /> : users.isLoading ? <ListSkeleton /> : !users.data?.items.length ? (
        <EmptyState title="No users found" />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow><TableCell>Name</TableCell><TableCell>Email</TableCell><TableCell>Role</TableCell>
                  <TableCell>Department</TableCell><TableCell>Joined</TableCell><TableCell>Active</TableCell></TableRow>
              </TableHead>
              <TableBody>
                {users.data.items.map((u) => (
                  <TableRow key={u.id}>
                    <TableCell>{u.full_name}</TableCell>
                    <TableCell>{u.email}</TableCell>
                    <TableCell>
                      <TextField select variant="standard" value={u.role} disabled={u.id === me?.id}
                        onChange={(e) => patch.mutate({ id: u.id, body: { role: e.target.value as Role } })}
                        inputProps={{ 'aria-label': `Role of ${u.email}` }}>
                        {ROLES.map((r) => <MenuItem key={r.value} value={r.value}>{r.label}</MenuItem>)}
                      </TextField>
                    </TableCell>
                    <TableCell>
                      {u.role === 'dept_admin' ? (
                        <TextField select variant="standard" value={u.department_id ?? ''}
                          onChange={(e) => patch.mutate({ id: u.id, body: { department_id: Number(e.target.value) } })}
                          inputProps={{ 'aria-label': `Department of ${u.email}` }}>
                          {depts.data?.map((d) => <MenuItem key={d.id} value={d.id}>{d.name}</MenuItem>)}
                        </TextField>
                      ) : deptName(u.department_id)}
                    </TableCell>
                    <TableCell>{fmtDate(u.created_at)}</TableCell>
                    <TableCell>
                      {u.id === me?.id ? <Chip size="small" label="You" /> : (
                        <Switch checked={u.is_active} inputProps={{ 'aria-label': `Active ${u.email}` }}
                          onChange={(e) => patch.mutate({ id: u.id, body: { is_active: e.target.checked } })} />
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination component="div" count={users.data.total} page={page} rowsPerPage={25} rowsPerPageOptions={[25]}
            onPageChange={(_, p) => setPage(p)} />
        </Card>
      )}
      <Dialog open={creating} onClose={() => setCreating(false)} fullWidth maxWidth="sm">
        <DialogTitle>Add user</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            {create.error && <Alert severity="error">{errorMessage(create.error)}</Alert>}
            <TextField label="Full name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            <TextField label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            <TextField label="Temporary password" type="password" required value={form.password}
              helperText="At least 8 characters with letters and numbers. Ask the user to change it." autoComplete="new-password"
              onChange={(e) => setForm({ ...form, password: e.target.value })} />
            <TextField select label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              {ROLES.map((r) => <MenuItem key={r.value} value={r.value}>{r.label}</MenuItem>)}
            </TextField>
            {form.role === 'dept_admin' && (
              <TextField select label="Department" required value={form.department_id}
                onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })}>
                {depts.data?.map((d) => <MenuItem key={d.id} value={d.id}>{d.name}</MenuItem>)}
              </TextField>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreating(false)}>Cancel</Button>
          <Button variant="contained" disabled={create.isPending} onClick={() => create.mutate()}>Create</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
