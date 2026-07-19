// Thin fetch-based API client for the Opium backend.

const TOKEN_KEY = "opium_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string) {
  localStorage.setItem(TOKEN_KEY, t);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(method: string, path: string, body?: any, isForm = false): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body !== undefined) {
    if (isForm) {
      payload = body; // FormData
    } else {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
  }
  const res = await fetch(`/api${path}`, { method, headers, body: payload });
  if (res.status === 401) {
    clearToken();
    throw new ApiError(401, "Unauthorized");
  }
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    throw new ApiError(res.status, data?.detail || `Request failed (${res.status})`);
  }
  return data as T;
}

export const api = {
  // auth
  login: (email: string, password: string) => {
    const fd = new FormData();
    fd.append("username", email);
    fd.append("password", password);
    return request<{ access_token: string; user: any }>("POST", "/auth/login", fd, true);
  },
  me: () => request<any>("GET", "/auth/me"),

  // generic
  get: <T = any>(path: string) => request<T>("GET", path),
  post: <T = any>(path: string, body?: any) => request<T>("POST", path, body),
  put: <T = any>(path: string, body?: any) => request<T>("PUT", path, body),
  del: <T = any>(path: string) => request<T>("DELETE", path),

  // market
  candles: (symbol: string, tf: string, count = 200) =>
    request<any>("GET", `/market/candles?symbol=${symbol}&tf=${tf}&count=${count}`),
  marketSymbols: () => request<any>("GET", "/market/symbols"),

  // dashboard
  dashboard: () => request<any>("GET", "/dashboard"),
};
