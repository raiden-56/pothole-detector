import { Box, Button, Container, Stack } from '@mui/material';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

import { Brand } from '@/components/Brand';
import { PageTransition } from '@/components/PageHeader';

export function PublicLayout({ children, narrow }: { children: ReactNode; narrow?: boolean }) {
  return (
    <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
      <Container maxWidth="lg">
        <Stack direction="row" sx={{ py: 2, alignItems: 'center', justifyContent: 'space-between' }} component="header">
          <Brand />
          <Stack direction="row" spacing={1}>
            <Button component={Link} to="/track" color="inherit">Track a report</Button>
            <Button component={Link} to="/login" variant="outlined">Sign in</Button>
          </Stack>
        </Stack>
      </Container>
      <Container maxWidth={narrow ? 'sm' : 'lg'} component="main" sx={{ pb: 8 }}>
        <PageTransition>{children}</PageTransition>
      </Container>
    </Box>
  );
}
