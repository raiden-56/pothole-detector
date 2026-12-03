import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { Provider } from 'react-redux';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import type { User } from '@/api/types';
import { makeStore } from '@/app/store';
import { buildTheme } from '@/theme/theme';

export const citizenUser: User = {
  id: 1, email: 'c@test.dev', full_name: 'Asha Rao', phone: null, role: 'citizen', permissions: ['reports:create'],
  department_id: null, city_id: null, is_active: true, created_at: '2026-01-01T00:00:00Z', last_login_at: null,
};

export function renderWithProviders(ui: ReactElement, { route = '/', path = '*', user = null as User | null } = {}) {
  const store = makeStore({
    auth: { user, status: user ? 'authenticated' : 'anonymous' },
    ui: { themeMode: 'light', showDemo: true },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const result = render(
    <Provider store={store}>
      <QueryClientProvider client={client}>
        <ThemeProvider theme={buildTheme('light')}>
          <CssBaseline />
          <MemoryRouter initialEntries={[route]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <Routes>
              <Route path={path} element={ui} />
              <Route path="/login" element={<div>LOGIN PAGE</div>} />
              <Route path="/app" element={<div>CITIZEN HOME</div>} />
              <Route path="/admin" element={<div>ADMIN HOME</div>} />
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    </Provider>,
  );
  return { ...result, store };
}

export function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }));
}
