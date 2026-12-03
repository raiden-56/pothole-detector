import AddPhotoAlternateOutlinedIcon from '@mui/icons-material/AddPhotoAlternateOutlined';
import CloseIcon from '@mui/icons-material/Close';
import PhotoCameraOutlinedIcon from '@mui/icons-material/PhotoCameraOutlined';
import { Alert, Box, Button, IconButton, Stack, Typography } from '@mui/material';
import { useEffect, useMemo, useRef, useState } from 'react';

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const VIDEO_TYPES = ['video/mp4', 'video/quicktime', 'video/webm'];

export interface PickerLimits { maxFiles: number; maxImageMb: number; maxVideoMb: number; allowVideo: boolean }

export function validateFiles(files: File[], limits: PickerLimits): string | null {
  if (files.length > limits.maxFiles) return `At most ${limits.maxFiles} files`;
  const videos = files.filter((f) => f.type.startsWith('video/'));
  if (videos.length && !limits.allowVideo) return 'Video is not accepted here';
  if (videos.length && files.length > 1) return 'Upload a single video, or up to several photos — not both';
  for (const f of files) {
    if (f.type.startsWith('video/')) {
      if (!VIDEO_TYPES.includes(f.type)) return `${f.name}: use MP4, MOV or WebM`;
      if (f.size > limits.maxVideoMb * 1024 * 1024) return `${f.name}: videos must be under ${limits.maxVideoMb} MB`;
    } else {
      if (!IMAGE_TYPES.includes(f.type)) return `${f.name}: use JPEG, PNG or WebP`;
      if (f.size > limits.maxImageMb * 1024 * 1024) return `${f.name}: photos must be under ${limits.maxImageMb} MB`;
    }
  }
  return null;
}

export function MediaPicker({ files, onChange, limits }: {
  files: File[]; onChange: (files: File[]) => void; limits: PickerLimits;
}) {
  const [error, setError] = useState<string | null>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const uploadRef = useRef<HTMLInputElement>(null);
  const previews = useMemo(() => files.map((f) => ({ file: f, url: URL.createObjectURL(f) })), [files]);
  useEffect(() => () => previews.forEach((p) => URL.revokeObjectURL(p.url)), [previews]);

  const add = (list: FileList | null) => {
    if (!list) return;
    const next = [...files, ...Array.from(list)];
    const err = validateFiles(next, limits);
    setError(err);
    if (!err) onChange(next);
  };

  return (
    <Box>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
        <Button variant="contained" color="secondary" startIcon={<PhotoCameraOutlinedIcon />}
          onClick={() => cameraRef.current?.click()}>Take photo</Button>
        <Button variant="outlined" startIcon={<AddPhotoAlternateOutlinedIcon />} onClick={() => uploadRef.current?.click()}>
          Upload {limits.allowVideo ? 'photos or a video' : 'photos'}
        </Button>
        <input ref={cameraRef} hidden type="file" accept="image/*" capture="environment" data-testid="camera-input"
          onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
        <input ref={uploadRef} hidden type="file" multiple data-testid="upload-input"
          accept={limits.allowVideo ? 'image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm'
            : 'image/jpeg,image/png,image/webp'}
          onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
      </Stack>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
        Up to {limits.maxFiles} photos (≤ {limits.maxImageMb} MB each){limits.allowVideo &&
          `, or one video (≤ ${limits.maxVideoMb} MB)`}. Photos with GPS metadata are located automatically.
      </Typography>
      {error && <Alert severity="warning" sx={{ mt: 1 }}>{error}</Alert>}
      {previews.length > 0 && (
        <Box sx={{ display: 'grid', gap: 1, mt: 2, gridTemplateColumns: 'repeat(auto-fill, minmax(120px, 1fr))' }}>
          {previews.map((p, i) => (
            <Box key={p.url} sx={{ position: 'relative', borderRadius: 2, overflow: 'hidden', bgcolor: 'grey.900',
              aspectRatio: '4 / 3' }}>
              {p.file.type.startsWith('video/') ? (
                <video src={p.url} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
              ) : (
                <img src={p.url} alt={`Selected ${i + 1}`} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
              )}
              <IconButton size="small" aria-label={`Remove ${p.file.name}`}
                onClick={() => onChange(files.filter((_, j) => j !== i))}
                sx={{ position: 'absolute', top: 4, right: 4, bgcolor: 'rgba(0,0,0,.55)', color: '#fff',
                  '&:hover': { bgcolor: 'rgba(0,0,0,.75)' } }}>
                <CloseIcon fontSize="small" />
              </IconButton>
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}
