import { Box, Typography } from '@mui/material';
import { Link } from 'react-router-dom';

export function Brand({ compact }: { compact?: boolean }) {
  return (
    <Box component={Link} to="/" sx={{ display: 'flex', alignItems: 'center', gap: 1, color: 'text.primary',
      textDecoration: 'none' }} aria-label="SmartRoad AI home">
      <img src="/favicon.svg" width={28} height={28} alt="" />
      {!compact && <Typography variant="h6" sx={{ letterSpacing: '-0.01em' }}>SmartRoad <Box component="span"
        sx={{ color: 'secondary.main' }}>AI</Box></Typography>}
    </Box>
  );
}
