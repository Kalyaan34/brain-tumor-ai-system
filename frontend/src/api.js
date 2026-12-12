import axios from 'axios'

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8005').replace(/\/$/, '')
const TOKEN_KEY = 'mediai.session'

export const api = axios.create({ baseURL: API_URL, timeout: 90000 })

export function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(TOKEN_KEY)) || null
  } catch {
    return null
  }
}

export function saveSession(session) {
  try {
    if (session) localStorage.setItem(TOKEN_KEY, JSON.stringify(session))
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable (private mode) - session lasts for this tab only */
  }
}

let onUnauthorized = () => {}
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

api.interceptors.request.use((config) => {
  const s = loadSession()
  if (s?.token) config.headers.Authorization = `Bearer ${s.token}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && !err.config.url.startsWith('/auth/')) onUnauthorized()
    return Promise.reject(err)
  },
)

/** Turn any axios error into one readable sentence. */
export function errorMessage(err) {
  if (!err.response) {
    if (err.code === 'ECONNABORTED') return 'The server took too long to answer. Try again in a moment.'
    return `Can't reach the server at ${API_URL}. It may be starting up (free hosting sleeps when idle) — wait 30 seconds and try again.`
  }
  const d = err.response.data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d) && d.length) {
    const first = d[0]
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : ''
    if (field === 'email') return 'Enter a valid email address.'
    if (field === 'password') return 'Password must be at least 8 characters.'
    if (field === 'name') return 'Enter your full name (at least 2 characters).'
    return first.msg || 'Check the form and try again.'
  }
  return `Something went wrong (error ${err.response.status}). Try again.`
}
