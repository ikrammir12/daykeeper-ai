const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const OWNER_KEY = 'daykeeper.ownerId';

export function getOwnerId(): number {
  const stored = Number(localStorage.getItem(OWNER_KEY));
  const configured = Number(import.meta.env.VITE_OWNER_ID || 1);
  return Number.isInteger(stored) && stored > 0
    ? stored
    : Number.isInteger(configured) && configured > 0 ? configured : 1;
}

export function setOwnerId(value: number): void {
  if (!Number.isInteger(value) || value <= 0) throw new Error('Owner ID must be a positive integer.');
  localStorage.setItem(OWNER_KEY, String(value));
  window.dispatchEvent(new CustomEvent('daykeeper-owner-changed'));
}

function addOwner(path: string, owner = true): string {
  if (!owner) return path;
  const [pathname, query = ''] = path.split('?');
  const params = new URLSearchParams(query);
  if (!params.has('owner_id')) params.set('owner_id', String(getOwnerId()));
  return `${pathname}?${params.toString()}`;
}

async function request<T>(path: string, init: RequestInit = {}, owner = true): Promise<T> {
  const url = `${API_BASE}${addOwner(path, owner)}`;
  const headers = new Headers(init.headers || {});
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  let response: Response;
  try {
    response = await fetch(url, { ...init, headers });
  } catch {
    throw new Error('Cannot connect to Daykeeper API. Start FastAPI on http://127.0.0.1:8000.');
  }
  const text = await response.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!response.ok) {
    const value = data as { detail?: unknown; error?: { message?: string } } | null;
    const detailValue = value && typeof value === 'object' ? value.detail : null;
    const detail = value && typeof value === 'object'
      ? (typeof detailValue === 'string'
        ? detailValue
        : detailValue && typeof detailValue === 'object' && 'message' in detailValue
          ? String((detailValue as { message?: unknown }).message || '')
          : value.error?.message)
      : null;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return data as T;
}

export const api = {
  get: <T,>(path: string, owner = true) => request<T>(path, { method: 'GET' }, owner),
  post: <T,>(path: string, body?: unknown, owner = true) => request<T>(path, {
    method: 'POST', body: body === undefined ? undefined : JSON.stringify(body),
  }, owner),
  patch: <T,>(path: string, body: unknown, owner = true) => request<T>(path, {
    method: 'PATCH', body: JSON.stringify(body),
  }, owner),
  delete: <T,>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T,>(path: string, form: FormData, owner = true) => request<T>(path, { method: 'POST', body: form }, owner),
};

export function isoFromLocal(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) throw new Error('Enter a valid date and time.');
  return date.toISOString();
}

export function localDateTimeInput(value?: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

export function localDateInput(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

type FormatPrefs = { date_format?: 'medium' | 'us' | 'iso'; time_format?: '12h' | '24h' };
const FORMAT_KEY = 'daykeeper.format';

export function setFormatPrefs(value: FormatPrefs): void {
  localStorage.setItem(FORMAT_KEY, JSON.stringify({ date_format: value.date_format, time_format: value.time_format }));
}
function formatPrefs(): FormatPrefs {
  try { return JSON.parse(localStorage.getItem(FORMAT_KEY) || '{}'); } catch { return {}; }
}
export function formatTime(value?: string | null): string {
  const date = new Date(value || '');
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', hour12: formatPrefs().time_format !== '24h' }).format(date);
}
export function formatDay(value?: string | null): string {
  const date = new Date(value || '');
  if (Number.isNaN(date.getTime())) return 'Not set';
  const { date_format } = formatPrefs();
  if (date_format === 'iso') return dayKey(date);
  if (date_format === 'us') return new Intl.DateTimeFormat('en-US').format(date);
  return new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' }).format(date);
}
export function formatDate(value?: string | null): string {
  return value ? `${formatDay(value)}, ${formatTime(value)}` : 'Not set';
}
export function dayKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}
/** Interpret a wall-clock date and time in an IANA timezone and return UTC ISO. */
export function zonedToIso(day: string, time: string, timeZone: string): string {
  const wall = Date.parse(`${day}T${time}:00Z`);
  if (Number.isNaN(wall)) throw new Error('Enter a valid date and time.');
  const offset = (at: number) => {
    const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }).formatToParts(new Date(at)).map(p => [p.type, p.value]));
    return Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second) - at;
  };
  return new Date(wall - offset(wall - offset(wall))).toISOString();
}

export function timeAgo(value?: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const formatter = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' });
  const units: [number, Intl.RelativeTimeFormatUnit][] = [
    [60, 'second'], [3600, 'minute'], [86400, 'hour'], [604800, 'day'], [2592000, 'week'], [31536000, 'month'],
  ];
  let valueToFormat = seconds;
  let unit: Intl.RelativeTimeFormatUnit = 'second';
  for (const [limit, candidate] of units) {
    if (Math.abs(valueToFormat) >= limit) { valueToFormat = Math.round(seconds / limit); unit = candidate; }
  }
  return formatter.format(valueToFormat, unit);
}
