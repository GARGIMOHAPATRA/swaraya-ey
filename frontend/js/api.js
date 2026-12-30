// SAARTHI AI — Authenticated REST API client

const TOKEN_KEY = 'saarthi_token';
const USER_KEY = 'saarthi_user';

export function getToken() { return localStorage.getItem(TOKEN_KEY); }
export function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}
export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}
export function getCachedUser() {
  try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch { return null; }
}

export async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const resp = await fetch(url, { ...options, headers });
  const data = await resp.json().catch(() => ({ ok: false, error: `HTTP ${resp.status}` }));
  if (resp.status === 401 && !url.includes('/auth/login')) {
    clearSession();
    window.dispatchEvent(new CustomEvent('saarthi:unauthorized'));
  }
  if (!resp.ok || data.ok === false) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

export function authFileUrl(path) {
  const token = getToken();
  return `${path}${path.includes('?') ? '&' : '?'}token=${encodeURIComponent(token || '')}`;
}
