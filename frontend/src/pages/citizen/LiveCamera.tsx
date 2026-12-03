import FiberManualRecordIcon from '@mui/icons-material/FiberManualRecord';
import PhotoCameraOutlinedIcon from '@mui/icons-material/PhotoCameraOutlined';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import StopIcon from '@mui/icons-material/Stop';
import { Alert, Box, Button, Card, CardContent, Chip, LinearProgress, Stack, Typography } from '@mui/material';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { api, ApiError, errorMessage } from '@/api/client';
import type { LiveResult } from '@/api/types';
import type { ReportCreated } from '@/components/ReportForm';
import { PageHeader } from '@/components/PageHeader';
import { categoryLabel } from '@/utils/format';

const FRAME_WIDTH = 640;
const MIN_INTERVAL_MS = 600;
const MAX_RECORD_S = 120;

function canvasBlob(canvas: HTMLCanvasElement, quality = 0.75): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('capture failed'))), 'image/jpeg', quality));
}

export default function LiveCamera() {
  const navigate = useNavigate();
  const videoRef = useRef<HTMLVideoElement>(null);
  const overlayRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const runningRef = useRef(false);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<LiveResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [latency, setLatency] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [position, setPosition] = useState<GeolocationPosition | null>(null);
  // drive recording
  const recorderRef = useRef<MediaRecorder | null>(null);
  const trackRef = useRef<{ t: number; lat: number; lon: number }[]>([]);
  const [recording, setRecording] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);

  useEffect(() => {
    if (!('geolocation' in navigator)) return;
    const id = navigator.geolocation.watchPosition(setPosition, () => undefined, { enableHighAccuracy: true });
    return () => navigator.geolocation.clearWatch(id);
  }, []);

  const drawOverlay = useCallback((res: LiveResult | null) => {
    const canvas = overlayRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;
    canvas.width = video.clientWidth;
    canvas.height = video.clientHeight;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!res?.image) return;
    const sx = canvas.width / res.image.width;
    const sy = canvas.height / res.image.height;
    ctx.lineWidth = 3;
    ctx.font = '600 14px "IBM Plex Sans", sans-serif';
    for (const d of res.detections) {
      const [x1, y1, x2, y2] = d.box;
      ctx.strokeStyle = d.color;
      ctx.strokeRect(x1 * sx, y1 * sy, (x2 - x1) * sx, (y2 - y1) * sy);
      const label = `${categoryLabel(d.category_code ?? d.label)} ${Math.round(d.confidence * 100)}%`;
      const w = ctx.measureText(label).width + 10;
      ctx.fillStyle = d.color;
      ctx.fillRect(x1 * sx, Math.max(0, y1 * sy - 22), w, 22);
      ctx.fillStyle = '#fff';
      ctx.fillText(label, x1 * sx + 5, Math.max(15, y1 * sy - 6));
    }
  }, []);

  const loop = useCallback(async () => {
    const video = videoRef.current;
    const grab = document.createElement('canvas');
    while (runningRef.current && video) {
      const started = performance.now();
      try {
        if (video.videoWidth) {
          grab.width = FRAME_WIDTH;
          grab.height = Math.round((video.videoHeight / video.videoWidth) * FRAME_WIDTH);
          grab.getContext('2d')!.drawImage(video, 0, 0, grab.width, grab.height);
          const form = new FormData();
          form.append('file', await canvasBlob(grab, 0.7), 'frame.jpg');
          const res = await api.upload<LiveResult>('/inference/frame', form);
          if (!runningRef.current) break;
          setResult(res);
          drawOverlay(res);
          setLatency(Math.round(performance.now() - started));
          setError(null);
        }
      } catch (e) {
        setError(errorMessage(e));
        if (e instanceof ApiError && e.status === 429) await new Promise((r) => setTimeout(r, 5000));
        else if (e instanceof ApiError && e.status === 503) await new Promise((r) => setTimeout(r, 3000));
      }
      const wait = MIN_INTERVAL_MS - (performance.now() - started);
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    }
  }, [drawOverlay]);

  const start = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } }, audio: false });
      streamRef.current = stream;
      videoRef.current!.srcObject = stream;
      await videoRef.current!.play();
      runningRef.current = true;
      setRunning(true);
      void loop();
    } catch {
      setError('Camera access was denied or no camera is available. Use "Report damage" to upload a photo instead.');
    }
  };

  const stop = useCallback(() => {
    runningRef.current = false;
    setRunning(false);
    recorderRef.current?.state === 'recording' && recorderRef.current.stop();
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    drawOverlay(null);
  }, [drawOverlay]);

  useEffect(() => stop, [stop]);

  const submit = async (form: FormData) => {
    setBusy(true);
    try {
      const created = await api.upload<ReportCreated>('/reports', form);
      stop();
      navigate(`/app/reports/${created.id}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const capture = async () => {
    const video = videoRef.current;
    if (!video?.videoWidth) return;
    const c = document.createElement('canvas');
    c.width = video.videoWidth;
    c.height = video.videoHeight;
    c.getContext('2d')!.drawImage(video, 0, 0);
    const form = new FormData();
    form.append('files', await canvasBlob(c, 0.9), 'live-capture.jpg');
    form.append('source', 'live');
    if (position) {
      form.append('latitude', String(position.coords.latitude));
      form.append('longitude', String(position.coords.longitude));
      form.append('accuracy_m', String(position.coords.accuracy));
    }
    await submit(form);
  };

  // ---- drive recording with GPS track (for video inspection)
  useEffect(() => {
    if (!recording) return;
    const t0 = performance.now();
    trackRef.current = [];
    const watch = navigator.geolocation?.watchPosition((p) => trackRef.current.push({
      t: (performance.now() - t0) / 1000, lat: p.coords.latitude, lon: p.coords.longitude }),
    () => undefined, { enableHighAccuracy: true });
    const timer = setInterval(() => {
      const s = Math.round((performance.now() - t0) / 1000);
      setRecordSeconds(s);
      if (s >= MAX_RECORD_S) recorderRef.current?.stop();
    }, 500);
    return () => {
      clearInterval(timer);
      if (watch !== undefined) navigator.geolocation.clearWatch(watch);
    };
  }, [recording]);

  const startRecording = () => {
    if (!streamRef.current || typeof MediaRecorder === 'undefined') {
      setError('Video recording is not supported in this browser.');
      return;
    }
    const chunks: Blob[] = [];
    const rec = new MediaRecorder(streamRef.current, { mimeType: MediaRecorder.isTypeSupported('video/webm') ? 'video/webm' : '' });
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => {
      setRecording(false);
      const blob = new Blob(chunks, { type: 'video/webm' });
      const form = new FormData();
      form.append('files', blob, 'drive.webm');
      form.append('source', 'video');
      if (trackRef.current.length) form.append('gps_track', JSON.stringify(trackRef.current));
      else if (position) {
        form.append('latitude', String(position.coords.latitude));
        form.append('longitude', String(position.coords.longitude));
      }
      void submit(form);
    };
    recorderRef.current = rec;
    rec.start(1000);
    setRecordSeconds(0);
    setRecording(true);
  };

  return (
    <>
      <PageHeader title="Live camera" subtitle="Point your camera at the road. Detections appear in real time; capture to report." />
      <Alert severity="warning" sx={{ mb: 2 }}>Do not use while driving. Ask a passenger or stop safely first.</Alert>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {result?.mode === 'demo' && (
        <Alert severity="warning" variant="outlined" sx={{ mb: 2 }}>
          AI demo mode: no trained model is configured, so no damage can be detected live. You can still capture and report.
        </Alert>
      )}
      <Stack direction={{ xs: 'column', lg: 'row' }} spacing={2}>
        <Box sx={{ flex: 2, position: 'relative', bgcolor: 'grey.900', borderRadius: 2, overflow: 'hidden', minHeight: 260,
          lineHeight: 0 }}>
          <video ref={videoRef} playsInline muted style={{ width: '100%', display: 'block' }} aria-label="Camera preview" />
          <canvas ref={overlayRef} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }} />
          {!running && (
            <Box sx={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center' }}>
              <Button variant="contained" color="secondary" size="large" startIcon={<PlayArrowIcon />} onClick={start}>
                Start camera
              </Button>
            </Box>
          )}
          {recording && (
            <Chip icon={<FiberManualRecordIcon />} color="error" label={`REC ${recordSeconds}s / ${MAX_RECORD_S}s`}
              sx={{ position: 'absolute', top: 12, left: 12 }} />
          )}
        </Box>
        <Card sx={{ flex: 1, minWidth: 280 }}>
          <CardContent>
            <Stack spacing={1.5}>
              <Typography variant="h6">Detections</Typography>
              {busy && <LinearProgress />}
              {!running ? <Typography color="text.secondary">Camera is off.</Typography> :
                !result?.detections.length ? <Typography color="text.secondary">No damage in view.</Typography> : (
                  result.detections.map((d, i) => (
                    <Stack key={i} direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                      <Box sx={{ width: 10, height: 10, borderRadius: '2px', bgcolor: d.color }} />
                      <Typography sx={{ flex: 1 }}>{categoryLabel(d.category_code ?? d.label)}</Typography>
                      <Typography className="mono">{Math.round(d.confidence * 100)}%</Typography>
                    </Stack>
                  ))
                )}
              <Typography variant="caption" color="text.secondary">
                {latency ? `Round trip ${latency} ms` : ''}{result?.inference_ms ? ` · model ${result.inference_ms} ms` : ''}
                <br />GPS: {position ? `±${Math.round(position.coords.accuracy)} m` : 'waiting…'}
              </Typography>
              <Button variant="contained" startIcon={<PhotoCameraOutlinedIcon />} disabled={!running || busy || recording}
                onClick={capture}>Capture & report</Button>
              {!recording ? (
                <Button variant="outlined" startIcon={<FiberManualRecordIcon />} disabled={!running || busy} onClick={startRecording}>
                  Record road video (with GPS track)
                </Button>
              ) : (
                <Button variant="outlined" color="error" startIcon={<StopIcon />} onClick={() => recorderRef.current?.stop()}>
                  Stop & submit video
                </Button>
              )}
              {running && <Button onClick={stop}>Stop camera</Button>}
            </Stack>
          </CardContent>
        </Card>
      </Stack>
    </>
  );
}
