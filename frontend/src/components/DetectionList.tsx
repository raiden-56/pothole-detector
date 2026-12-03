import CheckIcon from '@mui/icons-material/Check';
import CloseIcon from '@mui/icons-material/Close';
import { Box, Chip, IconButton, MenuItem, Stack, TextField, Tooltip, Typography } from '@mui/material';
import { useMutation } from '@tanstack/react-query';

import { api } from '@/api/client';
import { useCategories, useInvalidateReport } from '@/api/queries';
import type { Detection } from '@/api/types';

export function DetectionList({ reportId, detections, canVerify, highlightId, onHighlight }: {
  reportId: number; detections: Detection[]; canVerify: boolean; highlightId?: number | null;
  onHighlight?: (id: number) => void;
}) {
  const invalidate = useInvalidateReport(reportId);
  const { data: categories } = useCategories();
  const verify = useMutation({
    mutationFn: (b: { id: number; verified: boolean; category_code?: string }) =>
      api.post(`/reports/${reportId}/detections/${b.id}/verify`, { verified: b.verified, category_code: b.category_code }),
    onSuccess: invalidate,
  });
  if (!detections.length) return <Typography color="text.secondary">No detections.</Typography>;
  return (
    <Stack spacing={1} role="list">
      {detections.map((d) => (
        <Box key={d.id} role="listitem" onMouseEnter={() => onHighlight?.(d.id)}
          sx={{ display: 'flex', alignItems: 'center', gap: 1.5, p: 1, borderRadius: 2, border: 1,
            borderColor: highlightId === d.id ? 'secondary.main' : 'divider', opacity: d.verified === false ? 0.55 : 1 }}>
          <Box sx={{ width: 12, height: 12, borderRadius: '3px', bgcolor: d.category_color, flexShrink: 0 }} />
          <Box sx={{ flex: 1, minWidth: 0 }}>
            {canVerify ? (
              <TextField select variant="standard" value={d.category_code} sx={{ minWidth: 170 }}
                onChange={(e) => verify.mutate({ id: d.id, verified: true, category_code: e.target.value })}
                inputProps={{ 'aria-label': 'Damage category' }}>
                {categories?.map((c) => <MenuItem key={c.code} value={c.code}>{c.name}</MenuItem>)}
              </TextField>
            ) : (
              <Typography sx={{ fontWeight: 600 }}>{d.category_name}</Typography>
            )}
            <Typography variant="caption" color="text.secondary" component="div">
              {Math.round(d.confidence * 100)}% confidence · {(d.area_ratio * 100).toFixed(1)}% of image
              {d.source === 'manual' && ' · added by reviewer'}
              {d.source === 'demo_seed' && ' · demo seed'}
              {d.timestamp_s != null && ` · at ${d.timestamp_s.toFixed(1)}s`}
              {d.track_id != null && ` · track #${d.track_id}`}
            </Typography>
          </Box>
          {d.verified === true && <Chip size="small" color="primary" label="Confirmed" />}
          {d.verified === false && <Chip size="small" label="False positive" />}
          {canVerify && d.source !== 'demo_seed' && (
            <Stack direction="row">
              <Tooltip title="Confirm detection">
                <IconButton size="small" aria-label="Confirm detection" onClick={() => verify.mutate({ id: d.id, verified: true })}>
                  <CheckIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              <Tooltip title="Mark as false positive">
                <IconButton size="small" aria-label="Mark as false positive" onClick={() => verify.mutate({ id: d.id, verified: false })}>
                  <CloseIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            </Stack>
          )}
        </Box>
      ))}
    </Stack>
  );
}
