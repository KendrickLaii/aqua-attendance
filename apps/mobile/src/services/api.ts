import Constants from 'expo-constants';
import { Platform } from 'react-native';
import { appVariant, deploymentLabel } from '../utils/deploymentLabel';
import { deleteItemAsync, getItemAsync, setItemAsync } from './storage';

const API_URL = (process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8000/api').trim();
const API_TIMEOUT_MS = 15_000;

const apiHost = (() => {
  try {
    return new URL(API_URL).host;
  } catch {
    return API_URL;
  }
})();

const APP_DIAGNOSTICS = {
  version: Constants.expoConfig?.version || 'unknown',
  build: String(Constants.expoConfig?.android?.versionCode || Constants.expoConfig?.ios?.buildNumber || 'dev'),
  environment: deploymentLabel(API_URL, appVariant()),
  apiHost,
};

function networkErrorHint(): string {
  const u = API_URL.toLowerCase();
  if (u.includes('localhost') || u.includes('127.0.0.1') || u.includes('10.0.2.2')) {
    return Platform.OS === 'web'
      ? 'Browser: set EXPO_PUBLIC_API_URL=http://localhost:8000/api in apps/mobile/.env, then npx expo start -c'
      : 'Use your PC LAN IP in .env (ipconfig), API: uvicorn --host 0.0.0.0, then npx expo start -c';
  }
  if (u.startsWith('http://')) {
    return 'Cloud API uses HTTP. Use a rebuilt APK (EAS build), not Expo Go. On phone, open the API URL in the browser to test Wi‑Fi.';
  }
  return 'Check phone internet, API URL in .env / eas.json, then rebuild or npx expo start -c';
}

const AUTH_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout', '/staff-shifts/login'];

let onUnauthorized: (() => void) | null = null;

/** Register handler when refresh fails (e.g. return user to login). */
export function setOnUnauthorized(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

function isAuthPath(path: string): boolean {
  return AUTH_PATHS.some((p) => path.startsWith(p));
}

async function getToken(): Promise<string | null> {
  return getItemAsync('accessToken');
}

async function setTokens(access: string, refresh: string): Promise<void> {
  await setItemAsync('accessToken', access);
  await setItemAsync('refreshToken', refresh);
}

async function clearTokens(): Promise<void> {
  await deleteItemAsync('accessToken');
  await deleteItemAsync('refreshToken');
  await deleteItemAsync('userData');
}

type RefreshResult = 'refreshed' | 'expired' | 'unavailable';

let refreshing: Promise<RefreshResult> | null = null;

async function fetchWithTimeout(url: string, options: RequestInit): Promise<Response> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Single-flight token refresh. Concurrent 401s share one /auth/refresh call so
 * the server's consume-once rotation doesn't invalidate parallel refreshes and
 * force a spurious logout.
 */
async function refreshAccessToken(): Promise<RefreshResult> {
  if (refreshing) return refreshing;

  refreshing = (async (): Promise<RefreshResult> => {
    const refreshToken = await getItemAsync('refreshToken');
    if (!refreshToken) return 'expired';
    try {
      const refreshRes = await fetchWithTimeout(`${API_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!refreshRes.ok) {
        if ([400, 401, 403].includes(refreshRes.status)) {
          await clearTokens();
          return 'expired';
        }
        return 'unavailable';
      }
      const data = await refreshRes.json();
      await setTokens(data.access_token, data.refresh_token);
      return 'refreshed';
    } catch {
      return 'unavailable';
    }
  })();

  try {
    return await refreshing;
  } finally {
    refreshing = null;
  }
}

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export class SessionExpiredError extends Error {
  constructor() {
    super('Session expired. Please sign in again.');
    this.name = 'SessionExpiredError';
  }
}

async function parseErrorBody(res: Response): Promise<{ message: string; detail: unknown }> {
  const err = await res.json().catch(() => null);
  if (!err) {
    return { message: res.statusText || 'Request failed', detail: undefined };
  }
  const detail = err.detail;
  if (typeof detail === 'string') return { message: detail, detail };
  if (Array.isArray(detail)) {
    return {
      message: detail.map((x: { msg?: string }) => x.msg || String(x)).join('; '),
      detail,
    };
  }
  if (typeof detail === 'object' && detail !== null) {
    const obj = detail as { message?: string };
    if (typeof obj.message === 'string') return { message: obj.message, detail };
  }
  // slowapi 429 uses `error` instead of `detail`
  const error = err.error;
  if (typeof error === 'string') return { message: error, detail: error };
  return { message: 'Request failed', detail };
}

async function _rawRequest(
  path: string,
  options: RequestInit = {},
): Promise<{ body: unknown; status: number; headers: Headers }> {
  const token = await getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetchWithTimeout(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new Error(`Cannot reach API at ${API_URL}. ${networkErrorHint()}`);
  }

  if (res.status === 401 && !isAuthPath(path)) {
    const refreshResult = await refreshAccessToken();
    if (refreshResult === 'refreshed') {
      const newToken = await getToken();
      if (newToken) headers.Authorization = `Bearer ${newToken}`;
      let retry: Response;
      try {
        retry = await fetchWithTimeout(`${API_URL}${path}`, { ...options, headers });
      } catch {
        throw new Error(`Cannot reach API at ${API_URL}. ${networkErrorHint()}`);
      }
      if (!retry.ok) {
        const parsed = await parseErrorBody(retry);
        const friendly = retry.status === 429
          ? `${parsed.message || 'Too many requests'}. Please try again later.`
          : parsed.message;
        throw new ApiError(`HTTP ${retry.status}: ${friendly}`, retry.status, parsed.detail);
      }
      return { body: retry.status === 204 ? undefined : await retry.json(), status: retry.status, headers: retry.headers };
    }
    if (refreshResult === 'unavailable') {
      throw new Error(`Cannot refresh session because the API is unavailable. ${networkErrorHint()}`);
    }
    onUnauthorized?.();
    throw new SessionExpiredError();
  }

  if (!res.ok) {
    const parsed = await parseErrorBody(res);
    const friendly = res.status === 429
      ? `${parsed.message || 'Too many requests'}. Please try again later.`
      : parsed.message;
    throw new ApiError(`HTTP ${res.status}: ${friendly}`, res.status, parsed.detail);
  }

  return { body: res.status === 204 ? undefined : await res.json(), status: res.status, headers: res.headers };
}

async function apiRequest<T = unknown>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  return _rawRequest(path, options).then((r) => r.body as T);
}

export async function apiRequestWithHeaders<T = unknown>(
  path: string,
  options: RequestInit = {},
): Promise<{ data: T; headers: Headers }> {
  const r = await _rawRequest(path, options);
  return { data: r.body as T, headers: r.headers };
}

export { apiRequest, setTokens, clearTokens, getToken, API_URL, APP_DIAGNOSTICS };
