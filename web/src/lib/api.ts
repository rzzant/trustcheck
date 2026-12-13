import type {
  ApiErrorEnvelope,
  AsyncCheckAcceptedResponse,
  AuthResponse,
  CheckHistoryResponse,
  CheckResultResponse,
  LanguageCode,
  UserOut,
} from "@/types/api";

const ACCESS_TOKEN_KEY = "trustcheck_web_access_token";
const REFRESH_TOKEN_KEY = "trustcheck_web_refresh_token";
const USER_KEY = "trustcheck_web_user";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status: number, code = "API_ERROR") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!raw) {
    throw new ApiClientError(
      "NEXT_PUBLIC_API_URL is not configured. Set it in web/.env.local.",
      500,
      "CONFIG_ERROR"
    );
  }
  return raw.replace(/\/+$/, "");
}

function getStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  return window.localStorage;
}

function saveSession(auth: AuthResponse): void {
  const store = getStorage();
  if (!store) return;
  store.setItem(ACCESS_TOKEN_KEY, auth.access_token);
  store.setItem(REFRESH_TOKEN_KEY, auth.refresh_token);
  store.setItem(USER_KEY, JSON.stringify(auth.user));
}

export function clearSession(): void {
  const store = getStorage();
  if (!store) return;
  store.removeItem(ACCESS_TOKEN_KEY);
  store.removeItem(REFRESH_TOKEN_KEY);
  store.removeItem(USER_KEY);
}

export function getStoredUser(): UserOut | null {
  const store = getStorage();
  if (!store) return null;
  const raw = store.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserOut;
  } catch {
    return null;
  }
}

async function parseError(res: Response): Promise<ApiClientError> {
  try {
    const data = (await res.json()) as ApiErrorEnvelope;
    if (data.error?.message) {
      return new ApiClientError(
        data.error.message,
        res.status,
        data.error.code ?? "API_ERROR"
      );
    }
  } catch {
    // non-JSON fallback
  }
  return new ApiClientError(`Request failed (${res.status})`, res.status);
}

async function refreshSession(): Promise<AuthResponse | null> {
  const store = getStorage();
  const refreshToken = store?.getItem(REFRESH_TOKEN_KEY);
  if (!refreshToken) return null;

  const res = await fetch(`${getApiBaseUrl()}/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!res.ok) {
    clearSession();
    return null;
  }
  const auth = (await res.json()) as AuthResponse;
  saveSession(auth);
  return auth;
}

export async function ensureGuestSession(
  language: LanguageCode = "en"
): Promise<UserOut> {
  const store = getStorage();
  const existingToken = store?.getItem(ACCESS_TOKEN_KEY);
  const existingUser = getStoredUser();
  if (existingToken && existingUser) {
    return existingUser;
  }

  const res = await fetch(`${getApiBaseUrl()}/v1/auth/guest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ language }),
  });
  if (!res.ok) {
    throw await parseError(res);
  }
  const auth = (await res.json()) as AuthResponse;
  saveSession(auth);
  return auth.user;
}

async function authorizedFetch(
  path: string,
  init: RequestInit = {},
  isMultipart = false
): Promise<Response> {
  const store = getStorage();
  let token = store?.getItem(ACCESS_TOKEN_KEY) ?? null;
  if (!token) {
    await ensureGuestSession();
    token = store?.getItem(ACCESS_TOKEN_KEY) ?? null;
  }

  const makeReq = (bearer: string | null) => {
    const headers: Record<string, string> = {
      ...(isMultipart ? {} : { "Content-Type": "application/json" }),
      ...(init.headers as Record<string, string> | undefined),
      ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
    };
    return fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers,
    });
  };

  let res = await makeReq(token);
  if (res.status === 401) {
    const refreshed = await refreshSession();
    if (refreshed) {
      res = await makeReq(refreshed.access_token);
    } else {
      await ensureGuestSession();
      const newToken = store?.getItem(ACCESS_TOKEN_KEY) ?? null;
      res = await makeReq(newToken);
    }
  }
  return res;
}

export async function submitTextCheck(params: {
  text: string;
  language: LanguageCode;
  contribute?: boolean;
}): Promise<CheckResultResponse> {
  const res = await authorizedFetch("/v1/checks/text", {
    method: "POST",
    body: JSON.stringify({
      text: params.text,
      language: params.language,
      contribute: Boolean(params.contribute),
    }),
  });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as CheckResultResponse;
}

export async function submitUrlCheck(params: {
  url: string;
  language: LanguageCode;
}): Promise<CheckResultResponse> {
  const res = await authorizedFetch("/v1/checks/url", {
    method: "POST",
    body: JSON.stringify({
      url: params.url,
      language: params.language,
    }),
  });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as CheckResultResponse;
}

export async function submitImageCheck(params: {
  file: File;
  language: LanguageCode;
}): Promise<AsyncCheckAcceptedResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("language", params.language);

  const res = await authorizedFetch(
    "/v1/checks/image",
    {
      method: "POST",
      body: form,
    },
    true
  );
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as AsyncCheckAcceptedResponse;
}

export async function fetchCheckDetail(
  checkId: string
): Promise<CheckResultResponse> {
  const res = await authorizedFetch(`/v1/checks/${checkId}`);
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as CheckResultResponse;
}

export async function fetchCheckHistory(
  limit = 25,
  cursor?: string | null
): Promise<CheckHistoryResponse> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (cursor) qs.set("cursor", cursor);
  const res = await authorizedFetch(`/v1/checks/history?${qs.toString()}`);
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as CheckHistoryResponse;
}

export async function deleteCheckById(checkId: string): Promise<void> {
  const res = await authorizedFetch(`/v1/checks/${checkId}`, {
    method: "DELETE",
  });
  if (!res.ok && res.status !== 204) throw await parseError(res);
}

export async function registerOrUpgradeAccount(params: {
  email: string;
  password: string;
  language: LanguageCode;
}): Promise<UserOut> {
  const res = await authorizedFetch("/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(params),
  });
  if (!res.ok) throw await parseError(res);
  const auth = (await res.json()) as AuthResponse;
  saveSession(auth);
  return auth.user;
}

export async function loginAccount(params: {
  email: string;
  password: string;
}): Promise<UserOut> {
  const res = await fetch(`${getApiBaseUrl()}/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw await parseError(res);
  const auth = (await res.json()) as AuthResponse;
  saveSession(auth);
  return auth.user;
}

export async function deleteMyAccount(): Promise<void> {
  const res = await authorizedFetch("/v1/me", { method: "DELETE" });
  if (!res.ok && res.status !== 204) throw await parseError(res);
  clearSession();
}
