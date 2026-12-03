import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { api, ApiError, buildUrl, errorMessage } from '@/api/client';
import { loadTokens, saveTokens } from '@/api/tokens';
import { ProtectedRoute } from '@/components/ProtectedRoute';
import Login from '@/pages/public/Login';
import { citizenUser, jsonResponse, renderWithProviders } from '@/test/utils';

describe('ProtectedRoute', () => {
  it('redirects anonymous users to login', () => {
    renderWithProviders(<ProtectedRoute><div>SECRET</div></ProtectedRoute>, { route: '/admin/reports' });
    expect(screen.getByText('LOGIN PAGE')).toBeInTheDocument();
  });
  it('sends users without the role to their own home', () => {
    renderWithProviders(<ProtectedRoute roles={['dept_admin']}><div>SECRET</div></ProtectedRoute>,
      { route: '/admin/reports', user: citizenUser });
    expect(screen.queryByText('SECRET')).toBeNull();
    expect(screen.getByText('CITIZEN HOME')).toBeInTheDocument();
  });
  it('renders for permitted roles', () => {
    renderWithProviders(<ProtectedRoute roles={['citizen']}><div>SECRET</div></ProtectedRoute>, { user: citizenUser });
    expect(screen.getByText('SECRET')).toBeInTheDocument();
  });
});

describe('Login page', () => {
  it('stores tokens and routes to the role home', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      jsonResponse({ access_token: 'acc', refresh_token: 'ref', expires_in: 3600, user: citizenUser }));
    const { store } = renderWithProviders(<Login />, { route: '/login', path: '/login' });
    await userEvent.type(screen.getByLabelText(/email/i), 'c@test.dev');
    await userEvent.type(screen.getByLabelText(/password/i), 'Secret123');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    await waitFor(() => expect(screen.getByText('CITIZEN HOME')).toBeInTheDocument());
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/login', expect.objectContaining({ method: 'POST' }));
    expect(loadTokens()?.accessToken).toBe('acc');
    expect(store.getState().auth.user?.email).toBe('c@test.dev');
  });
  it('shows the server error message', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      jsonResponse({ error: { code: 'invalid_credentials', message: 'Incorrect email or password' } }, 401));
    renderWithProviders(<Login />, { route: '/login', path: '/login' });
    await userEvent.type(screen.getByLabelText(/email/i), 'x@y.z');
    await userEvent.type(screen.getByLabelText(/password/i), 'nope');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Incorrect email or password')).toBeInTheDocument();
  });
});

describe('API client', () => {
  it('builds query strings without empty values', () => {
    expect(buildUrl('/reports', { a: 1, b: '', c: undefined, d: false })).toBe('/api/v1/reports?a=1&d=false');
  });
  it('refreshes an expired access token once and retries', async () => {
    saveTokens({ accessToken: 'old', refreshToken: 'r1' });
    const calls: string[] = [];
    vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      const url = String(input);
      const auth = (init?.headers as Record<string, string> | undefined)?.Authorization;
      calls.push(`${url} ${auth ?? ''}`);
      if (url.endsWith('/auth/refresh')) return jsonResponse({ access_token: 'new', refresh_token: 'r2', expires_in: 1, user: citizenUser });
      if (auth === 'Bearer old') return jsonResponse({ error: { code: 'unauthorized', message: 'Token expired' } }, 401);
      return jsonResponse({ ok: true });
    });
    await expect(api.get('/auth/me')).resolves.toEqual({ ok: true });
    expect(calls).toEqual(['/api/v1/auth/me Bearer old', '/api/v1/auth/refresh ', '/api/v1/auth/me Bearer new']);
    expect(loadTokens()).toEqual({ accessToken: 'new', refreshToken: 'r2' });
  });
  it('turns validation errors into a readable message', () => {
    const e = new ApiError(422, 'validation_error', 'Request validation failed',
      [{ loc: ['body', 'password'], msg: 'too short' }]);
    expect(errorMessage(e)).toBe('password: too short');
  });
  it('reports network failures clearly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(api.get('/x')).rejects.toMatchObject({ code: 'network_error' });
  });
});
