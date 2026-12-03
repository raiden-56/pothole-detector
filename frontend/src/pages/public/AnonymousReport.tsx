import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined';
import { Alert, AlertTitle, Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { PageHeader } from '@/components/PageHeader';
import { type ReportCreated, ReportForm } from '@/components/ReportForm';
import { PublicLayout } from '@/layouts/PublicLayout';

export default function AnonymousReport() {
  const [created, setCreated] = useState<ReportCreated | null>(null);
  const trackUrl = created ? `${window.location.origin}/track?ref=${created.reference}&token=${created.tracking_token}` : '';
  return (
    <PublicLayout>
      <Box sx={{ maxWidth: 820, mx: 'auto' }}>
        <PageHeader title="Report without an account"
          subtitle="Anonymous reports are limited to 3 photos and a few reports per hour to prevent abuse." />
        {created ? (
          <Card>
            <CardContent>
              <Alert severity="success" sx={{ mb: 2 }}>
                <AlertTitle>Report {created.reference} submitted</AlertTitle>
                Save this private tracking link — it is the only way to check the status without an account.
              </Alert>
              <Typography className="mono" sx={{ wordBreak: 'break-all', p: 1.5, bgcolor: 'action.hover', borderRadius: 1 }}>
                {trackUrl}
              </Typography>
              <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
                <Button startIcon={<ContentCopyOutlinedIcon />} onClick={() => navigator.clipboard?.writeText(trackUrl)}>
                  Copy link
                </Button>
                <Button component={Link} to={`/track?ref=${created.reference}&token=${created.tracking_token}`}
                  variant="contained">Track now</Button>
              </Stack>
            </CardContent>
          </Card>
        ) : (
          <ReportForm anonymous limits={{ maxFiles: 3, maxImageMb: 10, maxVideoMb: 0, allowVideo: false }}
            onCreated={setCreated} />
        )}
      </Box>
    </PublicLayout>
  );
}
