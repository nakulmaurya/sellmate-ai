const TOKEN_KEY = "sellmate_token"
const SELLER_KEY = "sellmate_seller"

export function getToken(): string | null {
  if (typeof window === "undefined") return null
  return localStorage.getItem(TOKEN_KEY)
}

export function getSeller(): { id: string; name: string; email: string } | null {
  if (typeof window === "undefined") return null
  const raw = localStorage.getItem(SELLER_KEY)
  return raw ? JSON.parse(raw) : null
}

export function saveAuth(token: string, seller: { id: string; name: string; email: string }) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(SELLER_KEY, JSON.stringify(seller))
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(SELLER_KEY)
}

export function isAuthenticated(): boolean {
  return !!getToken()
}
