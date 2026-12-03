import { Alert, Box, Button, Card, CardContent, Stack, TextField, Typography } from '@mui/material';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { api, errorMessage } from '@/api/client';
import type { TokenResponse } from '@/api/types';
import { loggedIn, useAppDispatch } from '@/app/store';
import { PublicLayout } from '@/layouts/PublicLayout';

export default function Register() {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: '', email: '', phone: '', password: '' });
  const weak = form.password.length > 0 && (form.password.length < 8 || !/\d/.test(form.password) || !/[a-z]/i.test(form.password));
  const register = useMutation({
    mutationFn: () => api.post<TokenResponse>('/auth/register', { ...form, phone: form.phone || null }),
    onSuccess: (data) => {
      dispatch(loggedIn(data));
      navigate('/app', { replace: true });
    },
  });
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  return (
    <PublicLayout narrow>
      <Card sx={{ mt: { xs: 2, md: 6 } }}>
        <CardContent sx={{ p: { xs: 3, md: 4 } }}>
          <Typography variant="h3" component="h1">Create your account</Typography>
          <Typography color="text.secondary" sx={{ mb: 3 }}>Track your reports and get notified when roads are fixed.</Typography>
          <Box component="form" onSubmit={(e) => { e.preventDefault(); register.mutate(); }}>
            <Stack spacing={2}>
              {register.error && <Alert severity="error">{errorMessage(register.error)}</Alert>}
              <TextField label="Full name" required value={form.full_name} onChange={set('full_name')} size="medium"
                autoComplete="name" />
              <TextField label="Email" type="email" required value={form.email} onChange={set('email')} size="medium"
                autoComplete="email" />
              <TextField label="Phone (optional)" value={form.phone} onChange={set('phone')} size="medium" autoComplete="tel" />
              <TextField label="Password" type="password" required value={form.password} onChange={set('password')}
                size="medium" autoComplete="new-password" error={weak}
                helperText="At least 8 characters with letters and numbers" />
              <Button type="submit" variant="contained" size="large" disabled={register.isPending || weak || !form.email}>
                Create account
              </Button>
            </Stack>
          </Box>
        </CardContent>
      </Card>
    </PublicLayout>
  );
}
