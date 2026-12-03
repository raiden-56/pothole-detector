import { clearTokens, loadTokens, saveTokens } from './tokens';
import type { TokenResponse } from './types';

export const API_URL = (import.meta.env.VITE_API_URL ?? '/api/v1').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
    public requestId?: string | null,
  ) {
    super(message);
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

interface RequestOptions {
  method?: string;
  json?: unknown;
  form?: FormData;
  query?: Query;
  auth?: boolean;
  signal?: AbortSignal;
  asBlob?: boolean;
}

let onAuthFailure: (() => void) | null = null;
export function setAuthFailureHandler(fn: () => void) {
  onAuthFailure = fn;
}

export function buildUrl(path: string, query?: Query): string {
  const url = `${API_URL}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') params.set(k, String(v));
  });
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  const tokens = loadTokens();
  if (!tokens?.refreshToken) return false;
  refreshing ??= (async () => {
    try {
      const r = await fetch(`${API_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: tokens.refreshToken }),
      });
      if (!r.ok) return false;
      const data = (await r.json()) as TokenResponse;
      saveTokens({ accessToken: data.access_token, refreshToken: data.refresh_token });
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

async function parseError(r: Response): Promise<ApiError> {
  try {
    const body = await r.json();
    const err = body?.error;
    if (err) return new ApiError(r.status, err.code, err.message, err.details, body.request_id);
    return new ApiError(r.status, 'http_error', body?.detail ?? r.statusText);
  } catch {
    return new ApiError(r.status, 'http_error', r.statusText || 'Request failed');
  }
}

export async function request<T>(path: string, opts: RequestOptions = {}, retried = false): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const tokens = opts.auth === false ? null : loadTokens();
  if (tokens?.accessToken) headers.Authorization = `Bearer ${tokens.accessToken}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.json);
  }
  let r: Response;
  try {
    r = await fetch(buildUrl(path, opts.query), { method: opts.method ?? 'GET', headers, body, signal: opts.signal });
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e;
    throw new ApiError(0, 'network_error', 'Cannot reach the server. Check your connection.');
  }
  if (r.status === 401 && tokens && !retried && opts.auth !== false) {
    if (await refreshTokens()) return request<T>(path, opts, true);
    clearTokens();
    onAuthFailure?.();
  }
  if (!r.ok) throw await parseError(r);
  if (opts.asBlob) return (await r.blob()) as T;
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}

export const api = {
  get: <T>(path: string, query?: Query, signal?: AbortSignal) => request<T>(path, { query, signal }),
  post: <T>(path: string, json?: unknown) => request<T>(path, { method: 'POST', json }),
  put: <T>(path: string, json?: unknown) => request<T>(path, { method: 'PUT', json }),
  patch: <T>(path: string, json?: unknown) => request<T>(path, { method: 'PATCH', json }),
  del: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, form: FormData, auth = true) => request<T>(path, { method: 'POST', form, auth }),
  blob: (path: string, query?: Query) => request<Blob>(path, { query, asBlob: true }),
};

export async function downloadFile(path: string, filename: string, query?: Query) {
  const blob = await api.blob(path, query);
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === 'validation_error' && Array.isArray(e.details)) {
      const first = e.details[0] as { loc?: string[]; msg?: string } | undefined;
      if (first) return `${first.loc?.slice(-1)[0] ?? 'field'}: ${first.msg}`;
    }
    return e.message;
  }
  return e instanceof Error ? e.message : 'Something went wrong';
}
