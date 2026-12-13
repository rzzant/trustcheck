import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

import type {
  ApiErrorEnvelope,
  AuthResponse,
  CheckHistoryResponse,
  CheckResultResponse,
  LanguageCode,
  UserOut,
} from "../types/api";

const ACCESS_TOKEN_KEY = "trustcheck_access_token";
const REFRESH_TOKEN_KEY = "trustcheck_refresh_token";
const USER_KEY = "trustcheck_user";

export function getApiBaseUrl(): string {
  const raw = process.env.EXPO_PUBLIC_API_URL?.trim();
  if (!raw) {
    throw new Error(
      "EXPO_PUBLIC_API_URL is not configured. Copy mobile/.env.example to mobile/.env and set your API URL."
    );
  }
  return raw.replace(/\/+$/, "");
}

async function setItem(key: string, value: string): Promise<void> {
  if (Platform.OS === "web") {
    if (typeof window !== "undefined" && window.sessionStorage) {
      window.sessionStorage.setItem(key, value);
    }
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

async function getItem(key: string): Promise<string | null> {
  if (Platform.OS === "web") {
    if (typeof window !== "undefined" && window.sessionStorage) {
      return window.sessionStorage.getItem(key);
    }
    return null;
  }
  return SecureStore.getItemAsync(key);
}

async function deleteItem(key: string): Promise<void> {
  if (Platform.OS === "web") {
    if (typeof window !== "undefined" && window.sessionStorage) {
      window.sessionStorage.removeItem(key);
    }
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

async function saveSession(auth: AuthResponse): Promise<void> {
  await setItem(ACCESS_TOKEN_KEY, auth.access_token);
  await setItem(REFRESH_TOKEN_KEY, auth.refresh_token);
  await setItem(USER_KEY, JSON.stringify(auth.user));
}

export async function clearSession(): Promise<void> {
  await deleteItem(ACCESS_TOKEN_KEY);
  await deleteItem(REFRESH_TOKEN_KEY);
  await deleteItem(USER_KEY);
}

export async function getStoredUser(): Promise<UserOut | null> {
  const raw = await getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserOut;
  } catch {
    return null;
  }
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as ApiErrorEnvelope;
    if (data.error?.message) return data.error.message;
  } catch {
    // fallback below
  }
  return `Request failed (${res.status})`;
}

async function refreshSession(): Promise<AuthResponse | null> {
  const refreshToken = await getItem(REFRESH_TOKEN_KEY);
  if (!refreshToken) return null;

  const res = await fetch(`${getApiBaseUrl()}/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!res.ok) {
    await clearSession();
    return null;
  }
  const auth = (await res.json()) as AuthResponse;
  await saveSession(auth);
  return auth;
}

export async function ensureGuestSession(
  language: LanguageCode = "en"
): Promise<UserOut> {
  const existingToken = await getItem(ACCESS_TOKEN_KEY);
  const existingUser = await getStoredUser();
  if (existingToken && existingUser) {
    return existingUser;
  }

  const res = await fetch(`${getApiBaseUrl()}/v1/auth/guest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ language }),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  const auth = (await res.json()) as AuthResponse;
  await saveSession(auth);
  return auth.user;
}

async function authorizedFetch(
  path: string,
  init: RequestInit = {}
): Promise<Response> {
  let token = await getItem(ACCESS_TOKEN_KEY);
  if (!token) {
    await ensureGuestSession();
    token = await getItem(ACCESS_TOKEN_KEY);
  }

  const makeReq = (bearer: string | null) =>
    fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
        ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
      },
    });

  let res = await makeReq(token);
  if (res.status === 401) {
    const refreshed = await refreshSession();
    if (refreshed) {
      res = await makeReq(refreshed.access_token);
    } else {
      await ensureGuestSession();
      const newToken = await getItem(ACCESS_TOKEN_KEY);
      res = await makeReq(newToken);
    }
  }
  return res;
}

export async function submitTextCheck(params: {
  text: string;
  language: LanguageCode;
}): Promise<CheckResultResponse> {
  const res = await authorizedFetch("/v1/checks/text", {
    method: "POST",
    body: JSON.stringify({
      text: params.text,
      language: params.language,
      contribute: false,
    }),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return (await res.json()) as CheckResultResponse;
}

export async function fetchCheckHistory(): Promise<CheckHistoryResponse> {
  const res = await authorizedFetch("/v1/checks/history?limit=15");
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return (await res.json()) as CheckHistoryResponse;
}

export async function upgradeGuestAccount(params: {
  email: string;
  password: string;
  language: LanguageCode;
}): Promise<UserOut> {
  const res = await authorizedFetch("/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  const auth = (await res.json()) as AuthResponse;
  await saveSession(auth);
  return auth.user;
}
