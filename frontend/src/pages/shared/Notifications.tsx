import { Box, Button, Card, List, ListItemButton, ListItemText, Typography } from '@mui/material';
import { useNavigate } from 'react-router-dom';

import { useMarkNotifications, useNotifications } from '@/api/queries';
import { useAppSelector } from '@/app/store';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/States';
import { timeAgo } from '@/utils/format';

export default function Notifications() {
  const q = useNotifications();
  const mark = useMarkNotifications();
  const navigate = useNavigate();
  const role = useAppSelector((s) => s.auth.user?.role);
  const base = role === 'citizen' ? '/app/reports' : '/admin/reports';
  return (
    <>
      <PageHeader title="Notifications" actions={(q.data?.unread ?? 0) > 0 && (
        <Button onClick={() => mark.mutate(undefined)}>Mark all as read</Button>
      )} />
      {q.error ? <ErrorState error={q.error} /> : q.isLoading ? <ListSkeleton /> : !q.data?.items.length ? (
        <EmptyState title="You're all caught up" description="Status changes on your reports will appear here." />
      ) : (
        <Card>
          <List disablePadding>
            {q.data.items.map((n) => (
              <ListItemButton key={n.id} divider onClick={() => {
                if (!n.is_read) mark.mutate(n.id);
                if (n.task_id && role !== 'citizen') navigate(`/admin/tasks/${n.task_id}`);
                else if (n.report_id) navigate(`${base}/${n.report_id}`);
              }}>
                <Box sx={{ width: 8, height: 8, borderRadius: '50%', mr: 2, flexShrink: 0,
                  bgcolor: n.is_read ? 'transparent' : 'secondary.main' }} />
                <ListItemText
                  primary={<Typography sx={{ fontWeight: n.is_read ? 400 : 600 }}>{n.title}</Typography>}
                  secondary={<>{n.body && <>{n.body}<br /></>}{timeAgo(n.created_at)}</>}
                />
              </ListItemButton>
            ))}
          </List>
        </Card>
      )}
    </>
  );
}
