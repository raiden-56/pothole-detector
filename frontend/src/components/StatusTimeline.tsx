import { Box, Stack, Typography } from '@mui/material';

import type { HistoryItem, ReportStatus } from '@/api/types';
import { fmtDateTime, STATUS_LABEL } from '@/utils/format';

export function StatusTimeline({ history }: { history: HistoryItem[] }) {
  return (
    <Stack component="ol" sx={{ listStyle: 'none', p: 0, m: 0 }} aria-label="Status history">
      {history.map((h, i) => {
        const last = i === history.length - 1;
        return (
          <Box component="li" key={h.id} sx={{ display: 'flex', gap: 1.5 }}>
            <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              <Box sx={{ width: 12, height: 12, mt: 0.6, borderRadius: '50%',
                bgcolor: last ? 'secondary.main' : 'primary.main', flexShrink: 0 }} />
              {!last && <Box sx={{ width: 2, flex: 1, bgcolor: 'divider', my: 0.5 }} />}
            </Box>
            <Box sx={{ pb: last ? 0 : 2 }}>
              <Typography variant="subtitle2">{STATUS_LABEL[h.to_status as ReportStatus] ?? h.to_status}</Typography>
              <Typography variant="caption" color="text.secondary">{fmtDateTime(h.created_at)}</Typography>
              {h.note && <Typography variant="body2" sx={{ mt: 0.25 }}>{h.note}</Typography>}
            </Box>
          </Box>
        );
      })}
    </Stack>
  );
}
