import { Alert, Box, Button, Card, CardContent, Link as MuiLink, Stack, TextField, Typography } from '@mui/material';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { api, errorMessage } from '@/api/client';
import type { TokenResponse } from '@/api/types';
import { loggedIn, useAppDispatch } from '@/app/store';
import { homeFor } from '@/components/ProtectedRoute';
import { PublicLayout } from '@/layouts/PublicLayout';

export default function Login() {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const login = useMutation({
    mutationFn: () => api.post<TokenResponse>('/auth/login', { email, password }),
    onSuccess: (data) => {
      dispatch(loggedIn(data));
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from ?? homeFor(data.user.role), { replace: true });
    },
  });
  return (
    <PublicLayout narrow>
      <Card sx={{ mt: { xs: 2, md: 8 } }}>
        <CardContent sx={{ p: { xs: 3, md: 4 } }}>
          <Typography variant="h3" component="h1">Sign in</Typography>
          <Typography color="text.secondary" sx={{ mb: 3 }}>Citizens, department admins and super admins.</Typography>
          <Box component="form" noValidate onSubmit={(e) => { e.preventDefault(); login.mutate(); }}>
            <Stack spacing={2}>
              {login.error && <Alert severity="error">{errorMessage(login.error)}</Alert>}
              <TextField label="Email" type="email" autoComplete="email" required value={email}
                onChange={(e) => setEmail(e.target.value)} size="medium" />
              <TextField label="Password" type="password" autoComplete="current-password" required value={password}
                onChange={(e) => setPassword(e.target.value)} size="medium" />
              <Button type="submit" variant="contained" size="large" disabled={login.isPending || !email || !password}>
                {login.isPending ? 'Signing in…' : 'Sign in'}
              </Button>
            </Stack>
          </Box>
          <Typography variant="body2" sx={{ mt: 3 }}>
            New here? <MuiLink component={Link} to="/register">Create an account</MuiLink> ·{' '}
            <MuiLink component={Link} to="/report">Report anonymously</MuiLink>
          </Typography>
        </CardContent>
      </Card>
    </PublicLayout>
  );
}
