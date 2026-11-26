import axios, { AxiosError } from "axios";

const TOKEN_KEY = "civichealth.token";

export const tokenStore = {
  get(): string | null {
    try {
      return sessionStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token: string | null) {
    try {
      if (token) sessionStorage.setItem(TOKEN_KEY, token);
      else sessionStorage.removeItem(TOKEN_KEY);
    } catch {
      /* storage unavailable (private mode) - token lives in memory only */
    }
  },
};

/** The only HTTP client. It talks to OUR backend; data.gov.in is never called from the browser. */
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  timeout: 60_000,
});

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

api.interceptors.response.use(
  (r) => r,
  (error: AxiosError) => {
    if (error.response?.status === 401 && tokenStore.get()) {
      tokenStore.set(null);
      onUnauthorized?.();
    }
    return Promise.reject(error);
  },
);

/** Human-readable message from any API error. */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) return "Cannot reach the CivicHealth server. Check that the backend is running.";
    const data = err.response.data as { detail?: unknown; errors?: { field: string; message: string }[] } | undefined;
    if (data?.errors?.length) return data.errors.map((e) => `${e.field || "request"}: ${e.message}`).join("; ");
    if (typeof data?.detail === "string") return data.detail;
    return `Request failed (HTTP ${err.response.status})`;
  }
  return err instanceof Error ? err.message : "Unexpected error";
}

/** Query params helper that drops empty values. */
export function params(obj: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(obj).filter(([, v]) => v !== undefined && v !== null && v !== ""));
}
