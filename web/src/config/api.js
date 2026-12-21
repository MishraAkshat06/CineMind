export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '/api'

export const API_ENDPOINTS = {
  health: `${API_BASE_URL}/health`,
  me: `${API_BASE_URL}/me`,
  meProfile: `${API_BASE_URL}/me/profile`,
  meRatings: `${API_BASE_URL}/me/ratings`,
  meAccount: `${API_BASE_URL}/me/account`,
  meOnboardingMovies: `${API_BASE_URL}/me/onboarding/movies`,
  meOnboarding: `${API_BASE_URL}/me/onboarding`,
  meChat: `${API_BASE_URL}/me/chat`,
  meRecommendations: (k = 10) => `${API_BASE_URL}/me/recommendations?k=${k}`,
  meSearch: `${API_BASE_URL}/me/search`,
  meFeedback: `${API_BASE_URL}/me/feedback`,
  meMovieDetails: (movieId) => `${API_BASE_URL}/me/movies/${movieId}`,
  meWatchlist: `${API_BASE_URL}/me/watchlist`,
  meWatchlistItem: (movieId) => `${API_BASE_URL}/me/watchlist/${movieId}`,
  meSessions: `${API_BASE_URL}/me/sessions`,
  meSession: (sessionId) => `${API_BASE_URL}/me/sessions/${sessionId}`,
  meSessionMessages: (sessionId) => `${API_BASE_URL}/me/sessions/${sessionId}/messages`,
}

export async function fetchHealth() {
  const response = await fetch(API_ENDPOINTS.health)
  if (!response.ok) {
    throw new Error(`Health check failed (${response.status})`)
  }
  return response.json()
}

export async function authFetch(url, accessToken, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  }
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }
  return fetch(url, { ...options, headers })
}

export function makeSessionId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  const bytes = new Uint8Array(16)
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    crypto.getRandomValues(bytes)
  } else {
    for (let i = 0; i < 16; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256)
    }
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}
