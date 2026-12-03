import AddIcon from '@mui/icons-material/Add';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { Alert, Box, Button, Card, CardActions, CardContent, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  IconButton, MenuItem, Stack, TextField, Typography } from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { api, errorMessage } from '@/api/client';
import { useDepartments, useTeams } from '@/api/queries';
import type { Team, TeamMember } from '@/api/types';
import { useAppSelector } from '@/app/store';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';

type Draft = Partial<Team> & { members: TeamMember[] };

export default function Teams() {
  const qc = useQueryClient();
  const isSuper = useAppSelector((s) => s.auth.user?.role === 'super_admin');
  const teams = useTeams();
  const depts = useDepartments();
  const [draft, setDraft] = useState<Draft | null>(null);
  const save = useMutation({
    mutationFn: (d: Draft) => {
      const body = { name: d.name, department_id: d.department_id, phone: d.phone || null, specialization: d.specialization || null,
        is_active: d.is_active ?? true, members: d.members.filter((m) => m.name.trim()).map(({ name, phone, role }) => ({ name, phone, role })) };
      return d.id ? api.put(`/maintenance/teams/${d.id}`, body) : api.post('/maintenance/teams', body);
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['teams'] }); setDraft(null); },
  });
  const deptName = (id: number) => depts.data?.find((d) => d.id === id)?.name ?? `#${id}`;
  return (
    <>
      <PageHeader title="Inspection & repair teams" actions={
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => { save.reset(); setDraft({ members: [{ name: '' }] }); }}>
          New team
        </Button>} />
      {teams.error ? <ErrorState error={teams.error} /> : teams.isLoading ? <ListSkeleton /> : !teams.data?.length ? (
        <EmptyState title="No teams yet" description="Create a team so verified reports can be assigned for repair." />
      ) : (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr', xl: '1fr 1fr 1fr' } }}>
          {teams.data.map((t) => (
            <Card key={t.id} sx={{ opacity: t.is_active ? 1 : 0.6 }}>
              <CardContent>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                  <Typography variant="h6" sx={{ flex: 1 }}>{t.name}</Typography>
                  {!t.is_active && <Chip size="small" label="Inactive" />}
                  <Chip size="small" color={t.open_tasks ? 'secondary' : 'default'} label={`${t.open_tasks} open`} />
                </Stack>
                <Typography variant="body2" color="text.secondary">
                  {t.specialization ?? 'General maintenance'}{isSuper && ` · ${deptName(t.department_id)}`}
                </Typography>
                <Typography variant="body2" sx={{ mt: 1 }}>{t.members.map((m) => m.name).join(', ') || 'No members listed'}</Typography>
              </CardContent>
              <CardActions><Button onClick={() => { save.reset(); setDraft({ ...t, members: [...t.members] }); }}>Edit</Button></CardActions>
            </Card>
          ))}
        </Box>
      )}
      <Dialog open={!!draft} onClose={() => setDraft(null)} fullWidth maxWidth="sm">
        <DialogTitle>{draft?.id ? 'Edit team' : 'New team'}</DialogTitle>
        {draft && (
          <DialogContent>
            <Stack spacing={2} sx={{ mt: 1 }}>
              {save.error && <Alert severity="error">{errorMessage(save.error)}</Alert>}
              <TextField label="Name" required value={draft.name ?? ''} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
              {isSuper && (
                <TextField select label="Department" value={draft.department_id ?? ''}
                  onChange={(e) => setDraft({ ...draft, department_id: Number(e.target.value) })}>
                  {depts.data?.map((d) => <MenuItem key={d.id} value={d.id}>{d.name}</MenuItem>)}
                </TextField>
              )}
              <TextField label="Specialization" value={draft.specialization ?? ''}
                onChange={(e) => setDraft({ ...draft, specialization: e.target.value })} />
              <TextField label="Contact phone" value={draft.phone ?? ''} onChange={(e) => setDraft({ ...draft, phone: e.target.value })} />
              <TextField select label="Status" value={draft.is_active === false ? 'inactive' : 'active'}
                onChange={(e) => setDraft({ ...draft, is_active: e.target.value === 'active' })}>
                <MenuItem value="active">Active</MenuItem><MenuItem value="inactive">Inactive</MenuItem>
              </TextField>
              <Typography variant="subtitle2">Members</Typography>
              {draft.members.map((m, i) => (
                <Stack key={i} direction="row" spacing={1}>
                  <TextField label="Name" value={m.name} sx={{ flex: 2 }}
                    onChange={(e) => setDraft({ ...draft, members: draft.members.map((x, j) => j === i ? { ...x, name: e.target.value } : x) })} />
                  <TextField label="Role" value={m.role ?? ''} sx={{ flex: 1 }}
                    onChange={(e) => setDraft({ ...draft, members: draft.members.map((x, j) => j === i ? { ...x, role: e.target.value } : x) })} />
                  <IconButton aria-label="Remove member" onClick={() => setDraft({ ...draft, members: draft.members.filter((_, j) => j !== i) })}>
                    <DeleteOutlineIcon />
                  </IconButton>
                </Stack>
              ))}
              <Button onClick={() => setDraft({ ...draft, members: [...draft.members, { name: '' }] })}>Add member</Button>
            </Stack>
          </DialogContent>
        )}
        <DialogActions>
          <Button onClick={() => setDraft(null)}>Cancel</Button>
          <Button variant="contained" disabled={!draft?.name || save.isPending} onClick={() => draft && save.mutate(draft)}>Save</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
