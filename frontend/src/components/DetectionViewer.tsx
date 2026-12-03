import { Box, FormControlLabel, Switch, Typography } from '@mui/material';
import { useState } from 'react';

import type { Detection, Media } from '@/api/types';
import { categoryLabel } from '@/utils/format';

/**
 * Shows the ORIGINAL image with detection boxes drawn as an SVG overlay (coordinates are in the
 * image's pixel space, so the overlay scales with the image). Rejected detections are dashed.
 */
export function DetectionViewer({ media, detections, highlightId, onSelect }: {
  media: Media;
  detections: Detection[];
  highlightId?: number | null;
  onSelect?: (id: number) => void;
}) {
  const [showBoxes, setShowBoxes] = useState(true);
  const w = media.width ?? 1;
  const h = media.height ?? 1;
  const boxes = detections.filter((d) => d.media_id === media.id && d.box[2] > d.box[0]);
  return (
    <Box>
      <Box sx={{ position: 'relative', borderRadius: 2, overflow: 'hidden', bgcolor: 'grey.900', lineHeight: 0 }}>
        <img src={media.url} alt="Road damage report" style={{ width: '100%', height: 'auto', display: 'block' }} />
        {showBoxes && boxes.length > 0 && (
          <svg
            viewBox={`0 0 ${w} ${h}`}
            preserveAspectRatio="none"
            style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
            data-testid="detection-overlay"
          >
            {boxes.map((d) => {
              const [x1, y1, x2, y2] = d.box;
              const active = highlightId === d.id;
              const sw = Math.max(2, w / 300) * (active ? 1.8 : 1);
              return (
                <g key={d.id} onClick={() => onSelect?.(d.id)} style={{ cursor: onSelect ? 'pointer' : 'default' }}>
                  <rect
                    x={x1} y={y1} width={x2 - x1} height={y2 - y1} fill="transparent"
                    stroke={d.category_color} strokeWidth={sw}
                    strokeDasharray={d.verified === false ? `${sw * 3} ${sw * 2}` : undefined}
                    data-testid="detection-box"
                  />
                  <rect x={x1} y={Math.max(0, y1 - w / 28)} width={Math.min(w - x1, w / 4.2)} height={w / 28}
                    fill={d.category_color} opacity={0.9} />
                  <text x={x1 + w / 160} y={Math.max(w / 40, y1 - w / 110)} fill="#fff" fontSize={w / 45}
                    fontFamily="IBM Plex Sans, sans-serif">
                    {`${categoryLabel(d.category_code)} ${Math.round(d.confidence * 100)}%`}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mt: 1 }}>
        <Typography variant="caption" color="text.secondary">
          {boxes.length ? `${boxes.length} box${boxes.length > 1 ? 'es' : ''} on this image` : 'No boxes on this image'}
          {media.frame_index != null && ` · frame ${media.frame_index} @ ${media.timestamp_s?.toFixed(1)}s`}
        </Typography>
        {boxes.length > 0 && (
          <FormControlLabel
            control={<Switch size="small" checked={showBoxes} onChange={(e) => setShowBoxes(e.target.checked)} />}
            label={<Typography variant="caption">Show boxes</Typography>}
          />
        )}
      </Box>
    </Box>
  );
}
