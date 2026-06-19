import { getToken, clearAuth } from "./auth"

const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

async function request<T>(
  method: string,
  path: string,
  params?: Record<string, string | number | boolean | undefined>,
  body?: unknown,
): Promise<T> {
  const url = new URL(`${BASE}${path}`)
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined) url.searchParams.set(k, String(v))
    }
  }
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers["Authorization"] = `Bearer ${token}`
  if (body) {
    headers["Content-Type"] = "application/json"
  }
  const res = await fetch(url.toString(), {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401 && path !== "/api/auth/login") {
    clearAuth()
    if (typeof window !== "undefined") window.location.href = "/login"
    throw new Error("Unauthorized")
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || "Request failed")
  }
  return res.json()
}

export const api = {
  get: <T>(path: string, params?: Record<string, string | number | boolean | undefined>) =>
    request<T>("GET", path, params),
  post: <T>(path: string, params?: Record<string, string | number | boolean | undefined>, body?: unknown) =>
    request<T>("POST", path, params, body),
  put: <T>(path: string, params?: Record<string, string | number | boolean | undefined>, body?: unknown) =>
    request<T>("PUT", path, params, body),
  patch: <T>(path: string, params?: Record<string, string | number | boolean | undefined>, body?: unknown) =>
    request<T>("PATCH", path, params, body),
  delete: <T>(path: string, params?: Record<string, string | number | boolean | undefined>) =>
    request<T>("DELETE", path, params),
}
