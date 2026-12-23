import axios from "axios";
import type { Meta } from "../types";

export const API_BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;
export const TOKEN_KEY = "tgai_token";

export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch { /* ignore storage errors */ }
}

let onUnauthorized: (() => void) | null = null;
export function registerUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

export const http = axios.create({ baseURL: API_BASE, timeout: 180_000 });

http.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = String(error?.config?.url ?? "");
    const isAuthAttempt = url.includes("/auth/login") || url.includes("/auth/register");
    if (axios.isAxiosError(error) && error.response?.status === 401 && !isAuthAttempt) {
      setToken(null);
      onUnauthorized?.();
    }
    return Promise.reject(error);
  },
);

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const body = error.response?.data?.error;
    if (body) {
      const details = body.details?.map((d: { field: string; message: string }) => `${d.field}: ${d.message}`);
      return details ? `${body.message} (${details.join("; ")})` : body.message;
    }
    return "Cannot reach the backend. Is it running?";
  }
  return error instanceof Error ? error.message : "Unexpected error";
}

export async function get<T>(url: string, params?: object): Promise<T> {
  return (await http.get(url, { params })).data.data as T;
}
export async function getPage<T>(url: string, params?: object): Promise<{ data: T; meta: Meta }> {
  return (await http.get(url, { params })).data;
}
export async function post<T>(url: string, body?: unknown): Promise<T> {
  return (await http.post(url, body)).data.data as T;
}
export async function downloadFile(url: string, filename: string): Promise<void> {
  const response = await http.get(url, { responseType: "blob" });
  const blobUrl = URL.createObjectURL(response.data);
  Object.assign(document.createElement("a"), { href: blobUrl, download: filename }).click();
  URL.revokeObjectURL(blobUrl);
}
