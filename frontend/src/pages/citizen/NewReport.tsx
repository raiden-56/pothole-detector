import { Box } from '@mui/material';
import { useNavigate } from 'react-router-dom';

import { PageHeader } from '@/components/PageHeader';
import { ReportForm } from '@/components/ReportForm';

export default function NewReport() {
  const navigate = useNavigate();
  return (
    <Box sx={{ maxWidth: 820 }}>
      <PageHeader title="Report road damage"
        subtitle="Add photos or a short video, confirm the location, and submit. AI analysis runs automatically." />
      <ReportForm limits={{ maxFiles: 5, maxImageMb: 10, maxVideoMb: 150, allowVideo: true }}
        onCreated={(r) => navigate(`/app/reports/${r.id}`, { replace: true })} />
    </Box>
  );
}
