import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined';
import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined';
import { Alert, Box, Button, Card, CardContent, Skeleton, Stack, Typography } from '@mui/material';
import type { ReactNode } from 'react';

import { errorMessage } from '@/api/client';

export function EmptyState({ title, description, action, icon }: {
  title: string; description?: string; action?: ReactNode; icon?: ReactNode;
}) {
  return (
    <Box sx={{ textAlign: 'center', py: 6, px: 2, color: 'text.secondary' }} role="status">
      <Box sx={{ fontSize: 44, mb: 1, color: 'divider' }}>{icon ?? <InboxOutlinedIcon fontSize="inherit" />}</Box>
      <Typography variant="h6" color="text.primary">{title}</Typography>
      {description && <Typography sx={{ mt: 0.5, maxWidth: 440, mx: 'auto' }}>{description}</Typography>}
      {action && <Box sx={{ mt: 2 }}>{action}</Box>}
    </Box>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Alert
      severity="error"
      icon={<ReportProblemOutlinedIcon />}
      action={onRetry && <Button color="inherit" size="small" onClick={onRetry}>Retry</Button>}
    >
      {errorMessage(error)}
    </Alert>
  );
}

export function CardsSkeleton({ count = 4, height = 96 }: { count?: number; height?: number }) {
  return (
    <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: `repeat(${count}, 1fr)` } }}>
      {Array.from({ length: count }).map((_, i) => <Skeleton key={i} variant="rounded" height={height} />)}
    </Box>
  );
}

export function ListSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <Stack spacing={1} aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} variant="rounded" height={52} />)}
    </Stack>
  );
}

export function StatCard({ label, value, hint, tone }: {
  label: string; value: ReactNode; hint?: string; tone?: 'default' | 'warning' | 'success' | 'error';
}) {
  const color = { default: 'text.primary', warning: 'secondary.main', success: 'primary.main', error: 'error.main' }[
    tone ?? 'default'];
  return (
    <Card>
      <CardContent>
        <Typography variant="body2" color="text.secondary">{label}</Typography>
        <Typography variant="h3" sx={{ mt: 0.5, color }}>{value}</Typography>
        {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
      </CardContent>
    </Card>
  );
}
