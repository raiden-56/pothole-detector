import AddAPhotoOutlinedIcon from '@mui/icons-material/AddAPhotoOutlined';
import AssignmentTurnedInOutlinedIcon from '@mui/icons-material/AssignmentTurnedInOutlined';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import { Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';

import { PublicLayout } from '@/layouts/PublicLayout';

const STEPS = [
  { icon: <AddAPhotoOutlinedIcon />, title: 'Capture', text: 'Photograph or film the damage. GPS tags the location.' },
  { icon: <FactCheckOutlinedIcon />, title: 'Detect', text: 'A YOLO model finds potholes and cracks and estimates inspection priority.' },
  { icon: <MapOutlinedIcon />, title: 'Review', text: 'The road department verifies the report and sees it on the city map.' },
  { icon: <AssignmentTurnedInOutlinedIcon />, title: 'Repair', text: 'A team is assigned; before/after photos prove the fix. You get notified.' },
];

export default function Landing() {
  return (
    <PublicLayout>
      <Box sx={{ py: { xs: 5, md: 10 }, maxWidth: 760 }}>
        <Typography variant="overline" color="secondary">Road damage, from photo to verified repair</Typography>
        <Typography variant="h1" sx={{ mt: 1, fontSize: { xs: '2rem', md: '3rem' } }}>
          Report a pothole in a minute. Watch it get fixed.
        </Typography>
        <Typography variant="h6" color="text.secondary" sx={{ mt: 2, fontWeight: 400 }}>
          SmartRoad AI helps citizens report damaged roads and helps road departments prioritise inspections,
          assign repair crews and prove the work was done.
        </Typography>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ mt: 4 }}>
          <Button size="large" variant="contained" color="secondary" component={Link} to="/register">
            Create a free account
          </Button>
          <Button size="large" variant="outlined" component={Link} to="/report">Report without an account</Button>
        </Stack>
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: 'repeat(4, 1fr)' } }}>
        {STEPS.map((s, i) => (
          <Card key={s.title} component={motion.div} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.08 * i }}>
            <CardContent>
              <Box sx={{ color: 'primary.main', mb: 1 }}>{s.icon}</Box>
              <Typography variant="overline" color="text.secondary">Step {i + 1}</Typography>
              <Typography variant="h5">{s.title}</Typography>
              <Typography color="text.secondary" sx={{ mt: 0.5 }}>{s.text}</Typography>
            </CardContent>
          </Card>
        ))}
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 4 }}>
        AI severity is an inspection-priority estimate from the photo, not a physical measurement. Every report is
        reviewed by a person before repair work is scheduled.
      </Typography>
    </PublicLayout>
  );
}
