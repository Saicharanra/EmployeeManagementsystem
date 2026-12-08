const ACCESS_KEY = 'ems_access_token';
const REFRESH_KEY = 'ems_refresh_token';
const USER_KEY = 'ems_user';

export function getTokens() {
  return {
    access: localStorage.getItem(ACCESS_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function setSession({ access, refresh, user }) {
  if (access) localStorage.setItem(ACCESS_KEY, access);
  if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function extractErrorMessage(payload, fallback = 'Request failed') {
  if (!payload) return fallback;
  if (typeof payload === 'string') return payload;
  if (payload.detail) return Array.isArray(payload.detail) ? payload.detail.join(', ') : String(payload.detail);
  if (payload.non_field_errors) {
    return Array.isArray(payload.non_field_errors)
      ? payload.non_field_errors.join(', ')
      : String(payload.non_field_errors);
  }
  const parts = [];
  for (const [key, val] of Object.entries(payload)) {
    if (Array.isArray(val)) {
      parts.push(`${key}: ${val.join(', ')}`);
    } else if (val && typeof val === 'object') {
      parts.push(`${key}: ${extractErrorMessage(val, '')}`);
    } else if (val !== undefined && val !== null) {
      parts.push(`${key}: ${val}`);
    }
  }
  return parts.length ? parts.join(' | ') : fallback;
}

let refreshPromise = null;

async function refreshAccessToken() {
  const { refresh } = getTokens();
  if (!refresh) return null;
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const resp = await fetch('/api/auth/token/refresh/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
      });
      if (!resp.ok) {
        clearSession();
        return null;
      }
      const data = await resp.json();
      setSession({ access: data.access, refresh: data.refresh || refresh });
      return data.access;
    } catch {
      clearSession();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiRequest(path, options = {}) {
  const { method = 'GET', body = null, auth = true, retry = true } = options;
  const headers = { ...(options.headers || {}) };
  let fetchBody = body;

  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    fetchBody = JSON.stringify(body);
  }

  if (auth) {
    const { access } = getTokens();
    if (access) {
      headers.Authorization = `Bearer ${access}`;
    }
  }

  const resp = await fetch(path, { method, headers, body: fetchBody });

  if (resp.status === 401 && auth && retry) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return apiRequest(path, { ...options, retry: false });
    }
    window.dispatchEvent(new CustomEvent('ems:auth-expired'));
  }

  if (resp.status === 204) {
    return null;
  }

  const contentType = resp.headers.get('Content-Type') || '';
  const data = contentType.includes('application/json') ? await resp.json() : await resp.text();

  if (!resp.ok) {
    throw new Error(extractErrorMessage(data, `HTTP ${resp.status}`));
  }
  return data;
}

export async function downloadReportFile(path, fallbackFilename) {
  const { access } = getTokens();
  const resp = await fetch(path, {
    headers: access ? { Authorization: `Bearer ${access}` } : {},
  });

  if (resp.status === 401) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return downloadReportFile(path, fallbackFilename);
    }
    window.dispatchEvent(new CustomEvent('ems:auth-expired'));
    throw new Error('Authentication expired.');
  }

  if (!resp.ok) {
    let msg = `Download failed (HTTP ${resp.status})`;
    try {
      const errData = await resp.json();
      msg = extractErrorMessage(errData, msg);
    } catch {
      // Ignore parse error
    }
    throw new Error(msg);
  }

  const disposition = resp.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : fallbackFilename;

  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
