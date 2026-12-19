import i18n from './i18n';

const TOKEN_KEY = 'lib_v2_token';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  errorCode: string;
  constructor(message: string, status: number, errorCode = 'UNKNOWN') {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
  }
}

export async function apiRequest<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Accept-Language': i18n.language || 'vi',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let res = await fetch(path, { ...options, headers, credentials: 'include' });

  // Attempt silent refresh on 401 once
  if (res.status === 401 && !path.includes('/auth/login') && !path.includes('/auth/refresh')) {
    const ref = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'include' });
    if (ref.ok) {
      const refData = await ref.json();
      setToken(refData.access_token);
      headers['Authorization'] = `Bearer ${refData.access_token}`;
      res = await fetch(path, { ...options, headers, credentials: 'include' });
    }
  }

  if (!res.ok) {
    let detail = res.statusText;
    let code = 'HTTP_ERROR';
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
      code = data.error_code || code;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status, code);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return (await res.text()) as unknown as T;
}

export function formatMoney(amount: number, lang = i18n.language): string {
  if (lang.startsWith('en')) {
    return `${amount.toLocaleString('en-US')} VND`;
  }
  return `${amount.toLocaleString('vi-VN')} ₫`;
}

export function formatDateLocal(iso: string | null | undefined, lang = i18n.language): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (lang.startsWith('en')) {
    return d.toISOString().slice(0, 10);
  }
  return d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function formatDateTimeLocal(iso: string | null | undefined, lang = i18n.language): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (lang.startsWith('en')) {
    return `${d.toISOString().slice(0, 10)} ${d.toTimeString().slice(0, 5)}`;
  }
  return `${d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })} ${d.toTimeString().slice(0, 5)}`;
}

export function downloadDueDateICS(title: string, barcode: string, dueDateIso: string): void {
  const cleanDue = dueDateIso.slice(0, 10).replace(/-/g, '');
  const ics = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//LibrarySystem//BonCuonSach//EN',
    'BEGIN:VEVENT',
    `UID:${barcode}-${cleanDue}@librarysystem.local`,
    `DTSTART;VALUE=DATE:${cleanDue}`,
    `SUMMARY:Library Due Date: ${title} (${barcode})`,
    'DESCRIPTION:Please return or renew this book on time.',
    'END:VEVENT',
    'END:VCALENDAR',
  ].join('\r\n');
  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `library-due-${barcode}.ics`;
  a.click();
  URL.revokeObjectURL(url);
}
