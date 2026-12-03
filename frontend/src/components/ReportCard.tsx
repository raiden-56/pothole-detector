import ImageNotSupportedOutlinedIcon from '@mui/icons-material/ImageNotSupportedOutlined';
import { Box, Card, CardActionArea, Stack, Typography } from '@mui/material';
import { Link } from 'react-router-dom';

import type { ReportListItem } from '@/api/types';
import { categoryLabel, timeAgo } from '@/utils/format';
import { DemoChip, SeverityChip, StatusChip } from './Chips';

export function ReportCard({ report, to }: { report: ReportListItem; to: string }) {
  return (
    <Card>
      <CardActionArea component={Link} to={to} sx={{ display: 'flex', alignItems: 'stretch', justifyContent: 'flex-start' }}>
        <Box sx={{ width: 112, minHeight: 96, flexShrink: 0, bgcolor: 'action.hover', display: 'grid', placeItems: 'center' }}>
          {report.thumbnail_url ? (
            <img src={report.thumbnail_url} alt="" loading="lazy" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
          ) : (
            <ImageNotSupportedOutlinedIcon color="disabled" />
          )}
        </Box>
        <Box sx={{ p: 1.5, minWidth: 0, flex: 1 }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 0.5 }}>
            <Typography variant="subtitle2" className="mono">{report.reference}</Typography>
            <StatusChip status={report.status} />
            <SeverityChip severity={report.severity} score={report.severity_score} />
            {report.is_demo && <DemoChip />}
          </Stack>
          <Typography variant="body2" color="text.secondary" noWrap sx={{ mt: 0.5 }}>
            {report.categories.length ? report.categories.map(categoryLabel).join(', ')
              : report.detection_mode === 'demo' ? 'AI demo mode — awaiting manual review' : 'No damage detected yet'}
          </Typography>
          <Typography variant="caption" color="text.secondary">{timeAgo(report.created_at)} · {report.source}</Typography>
        </Box>
      </CardActionArea>
    </Card>
  );
}
