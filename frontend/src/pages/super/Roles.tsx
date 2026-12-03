import { Alert, Card, Checkbox, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Tooltip, Typography }
  from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, errorMessage } from '@/api/client';
import { PageHeader } from '@/components/PageHeader';
import { ErrorState, ListSkeleton } from '@/components/States';

interface RoleRow { id: number; name: string; description: string; permissions: string[] }
interface PermRow { id: number; code: string; description: string }

export default function Roles() {
  const qc = useQueryClient();
  const roles = useQuery({ queryKey: ['roles'], queryFn: () => api.get<RoleRow[]>('/admin/roles') });
  const perms = useQuery({ queryKey: ['permissions'], queryFn: () => api.get<PermRow[]>('/admin/permissions') });
  const save = useMutation({
    mutationFn: ({ role, permissions }: { role: RoleRow; permissions: string[] }) =>
      api.put(`/admin/roles/${role.id}/permissions`, { permissions }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['roles'] }),
  });
  if (roles.error || perms.error) return <ErrorState error={roles.error ?? perms.error} />;
  if (!roles.data || !perms.data) return <ListSkeleton />;
  return (
    <>
      <PageHeader title="Roles & permissions" subtitle="Changes apply on the users' next request. Super admin always keeps every permission." />
      {save.error && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(save.error)}</Alert>}
      <Card>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Permission</TableCell>
                {roles.data.map((r) => <TableCell key={r.id} align="center">{r.name.replace('_', ' ')}</TableCell>)}
              </TableRow>
            </TableHead>
            <TableBody>
              {perms.data.map((p) => (
                <TableRow key={p.id} hover>
                  <TableCell>
                    <Typography variant="body2" className="mono">{p.code}</Typography>
                    <Typography variant="caption" color="text.secondary">{p.description}</Typography>
                  </TableCell>
                  {roles.data.map((r) => {
                    const has = r.permissions.includes(p.code);
                    const locked = r.name === 'super_admin';
                    return (
                      <TableCell key={r.id} align="center">
                        <Tooltip title={locked ? 'Protected role' : ''}>
                          <span>
                            <Checkbox checked={has} disabled={locked || save.isPending}
                              inputProps={{ 'aria-label': `${p.code} for ${r.name}` }}
                              onChange={(e) => save.mutate({ role: r, permissions: e.target.checked
                                ? [...r.permissions, p.code] : r.permissions.filter((x) => x !== p.code) })} />
                          </span>
                        </Tooltip>
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </Card>
    </>
  );
}
