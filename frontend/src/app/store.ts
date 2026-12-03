import { combineReducers, configureStore, createSlice, type PayloadAction } from '@reduxjs/toolkit';
import { type TypedUseSelectorHook, useDispatch, useSelector } from 'react-redux';

import { clearTokens, saveTokens } from '@/api/tokens';
import type { TokenResponse, User } from '@/api/types';

// ------------------------------------------------------------------ auth

interface AuthState {
  user: User | null;
  status: 'unknown' | 'authenticated' | 'anonymous';
}

const authSlice = createSlice({
  name: 'auth',
  initialState: { user: null, status: 'unknown' } as AuthState,
  reducers: {
    loggedIn(state, action: PayloadAction<TokenResponse>) {
      saveTokens({ accessToken: action.payload.access_token, refreshToken: action.payload.refresh_token });
      state.user = action.payload.user;
      state.status = 'authenticated';
    },
    userLoaded(state, action: PayloadAction<User>) {
      state.user = action.payload;
      state.status = 'authenticated';
    },
    loggedOut(state) {
      clearTokens();
      state.user = null;
      state.status = 'anonymous';
    },
  },
});

// ------------------------------------------------------------------ ui preferences

type ThemeMode = 'light' | 'dark';

function readPref<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem(key);
    return v === null ? fallback : (JSON.parse(v) as T);
  } catch {
    return fallback;
  }
}
function writePref(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* ignore */
  }
}

interface UiState {
  themeMode: ThemeMode;
  showDemo: boolean;
}

const uiSlice = createSlice({
  name: 'ui',
  initialState: {
    themeMode: readPref<ThemeMode>('smartroad.theme', 'light'),
    showDemo: readPref<boolean>('smartroad.showDemo', true),
  } as UiState,
  reducers: {
    toggleTheme(state) {
      state.themeMode = state.themeMode === 'light' ? 'dark' : 'light';
      writePref('smartroad.theme', state.themeMode);
    },
    setShowDemo(state, action: PayloadAction<boolean>) {
      state.showDemo = action.payload;
      writePref('smartroad.showDemo', action.payload);
    },
  },
});

export const { loggedIn, userLoaded, loggedOut } = authSlice.actions;
export const { toggleTheme, setShowDemo } = uiSlice.actions;

const rootReducer = combineReducers({ auth: authSlice.reducer, ui: uiSlice.reducer });

export function makeStore(preloaded?: Partial<ReturnType<typeof rootReducer>>) {
  return configureStore({ reducer: rootReducer, preloadedState: preloaded });
}

export const store = makeStore();
export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<AppStore['getState']>;
export type AppDispatch = AppStore['dispatch'];
export const useAppDispatch: () => AppDispatch = useDispatch;
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
