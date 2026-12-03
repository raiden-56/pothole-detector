/** Token persistence. Storage access is wrapped: private mode / blocked storage must not crash the app. */
const KEY = 'smartroad.auth';

export interface StoredAuth {
  accessToken: string;
  refreshToken: string;
}

let memory: StoredAuth | null = null;

export function loadTokens(): StoredAuth | null {
  if (memory) return memory;
  try {
    const raw = localStorage.getItem(KEY);
    memory = raw ? (JSON.parse(raw) as StoredAuth) : null;
  } catch {
    memory = null;
  }
  return memory;
}

export function saveTokens(t: StoredAuth): void {
  memory = t;
  try {
    localStorage.setItem(KEY, JSON.stringify(t));
  } catch {
    /* in-memory only */
  }
}

export function clearTokens(): void {
  memory = null;
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}
