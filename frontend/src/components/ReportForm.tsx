import SendOutlinedIcon from '@mui/icons-material/SendOutlined';
import { Alert, Box, Button, Card, CardContent, LinearProgress, Stack, TextField, Typography } from '@mui/material';
import { useMutation } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { api, errorMessage } from '@/api/client';
import { useGeolocation } from '@/hooks/useGeolocation';
import { LocationPicker, type PickedLocation } from './LocationPicker';
import { MediaPicker, type PickerLimits } from './MediaPicker';

export interface ReportCreated { id: number; reference: string; status: string; tracking_token?: string | null }

export function ReportForm({ anonymous, onCreated, limits }: {
  anonymous?: boolean; onCreated: (r: ReportCreated) => void; limits: PickerLimits;
}) {
  const geo = useGeolocation(true);
  const [files, setFiles] = useState<File[]>([]);
  const [description, setDescription] = useState('');
  const [honeypot, setHoneypot] = useState('');
  const [loc, setLoc] = useState<PickedLocation>({ source: 'gps' });

  useEffect(() => {
    if (geo.lat !== undefined && geo.lon !== undefined && loc.source === 'gps') {
      setLoc({ lat: geo.lat, lon: geo.lon, accuracy: geo.accuracy, source: 'gps' });
    }
  }, [geo.lat, geo.lon, geo.accuracy, loc.source]);

  const submit = useMutation({
    mutationFn: () => {
      const form = new FormData();
      files.forEach((f) => form.append('files', f));
      if (loc.lat !== undefined && loc.lon !== undefined) {
        form.append('latitude', String(loc.lat));
        form.append('longitude', String(loc.lon));
        if (loc.accuracy) form.append('accuracy_m', String(loc.accuracy));
        form.append('location_source', loc.source);
      }
      if (description.trim()) form.append('description', description.trim());
      if (anonymous) form.append('website', honeypot);
      return api.upload<ReportCreated>(anonymous ? '/reports/anonymous' : '/reports', form, !anonymous);
    },
    onSuccess: onCreated,
  });

  const ready = files.length > 0;
  return (
    <Box component="form" onSubmit={(e) => { e.preventDefault(); submit.mutate(); }}>
      <Stack spacing={2.5}>
        <Card>
          <CardContent>
            <Typography variant="h5" gutterBottom>1. Photos or video</Typography>
            <MediaPicker files={files} onChange={setFiles} limits={limits} />
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            <Typography variant="h5" gutterBottom>2. Location</Typography>
            <LocationPicker geo={geo} value={loc} onChange={setLoc}
              onLocate={() => { setLoc({ source: 'gps' }); geo.locate(); }} />
            {loc.lat === undefined && (
              <Typography variant="caption" color="text.secondary">
                No location yet — if your photo has GPS metadata we will use it.
              </Typography>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            <Typography variant="h5" gutterBottom>3. Details (optional)</Typography>
            <TextField fullWidth multiline minRows={3} label="What did you see?" value={description}
              onChange={(e) => setDescription(e.target.value)} inputProps={{ maxLength: anonymous ? 1000 : 2000 }}
              placeholder="e.g. Deep pothole in the left lane near the bus stop, two-wheelers swerving" />
            {/* Honeypot: hidden from people, bots tend to fill it */}
            {anonymous && (
              <Box sx={{ position: 'absolute', left: -10000 }} aria-hidden>
                <label>Website<input tabIndex={-1} autoComplete="off" value={honeypot}
                  onChange={(e) => setHoneypot(e.target.value)} /></label>
              </Box>
            )}
          </CardContent>
        </Card>
        {submit.error && <Alert severity="error">{errorMessage(submit.error)}</Alert>}
        {submit.isPending && <LinearProgress aria-label="Uploading" />}
        <Button type="submit" size="large" variant="contained" startIcon={<SendOutlinedIcon />}
          disabled={!ready || submit.isPending}>
          {submit.isPending ? 'Uploading…' : 'Submit report'}
        </Button>
      </Stack>
    </Box>
  );
}
