/**
 * Typed fetch wrapper for the TrialBridge backend.
 *
 * Responsibilities:
 *  - Build absolute URLs from the configured base.
 *  - Attach the patient-data API key only to patient-scoped requests.
 *  - Normalise backend errors into a single `ApiError` with a user-safe message.
 *  - Support request cancellation via `AbortSignal`.
 *
 * Privacy: error objects carry only the backend's generic `detail` string. No
 * patient values are ever attached to errors or logged.
 */

import { getApiKey } from '@/lib/session';
import { API_BASE_URL } from './config';

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly isNetworkError: boolean;
  readonly isTimeout: boolean;

  constructor(
    message: string,
    options: { status?: number; detail?: string; isNetworkError?: boolean; isTimeout?: boolean } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = options.status ?? 0;
    this.detail = options.detail ?? message;
    this.isNetworkError = options.isNetworkError ?? false;
    this.isTimeout = options.isTimeout ?? false;
  }

  /** A short, human-friendly headline for the error state UI. */
  get title(): string {
    if (this.isTimeout) return 'The request timed out';
    if (this.isNetworkError) return 'Could not reach the TrialBridge service';
    switch (this.status) {
      case 401:
      case 403:
        return 'Access to this information is not authorised';
      case 404:
        return 'We could not find that record';
      case 422:
        return 'Some information could not be accepted';
      case 503:
        return 'This feature is currently unavailable';
      default:
        return 'Something went wrong';
    }
  }
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  /** Attach the patient-data API key (`X-Patient-API-Key`) to this request. */
  patientAuth?: boolean;
  /** JSON request body (serialised automatically). */
  json?: unknown;
  /** Auto-abort after this many milliseconds. */
  timeoutMs?: number;
}

const DEFAULT_TIMEOUT_MS = 20_000;
const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

function readCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

function buildUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
}

function extractDetail(payload: unknown): string | null {
  if (!payload || typeof payload !== 'object') return null;
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === 'string') return detail;
  // FastAPI validation errors: [{loc, msg, type}, ...]
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === 'string') return first.msg;
    return 'The request contained values that could not be validated.';
  }
  return null;
}

/**
 * Perform a typed request against the backend.
 *
 * @throws {ApiError} for non-2xx responses, network failures and timeouts.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { patientAuth, json, timeoutMs = DEFAULT_TIMEOUT_MS, headers, signal, ...rest } = options;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  // Chain an externally supplied signal so callers can cancel too.
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener('abort', () => controller.abort(), { once: true });
  }

  const finalHeaders = new Headers(headers);
  finalHeaders.set('Accept', 'application/json');
  if (json !== undefined && !finalHeaders.has('Content-Type')) {
    finalHeaders.set('Content-Type', 'application/json');
  }
  if (patientAuth) {
    const key = getApiKey();
    if (key) finalHeaders.set('X-Patient-API-Key', key);
  }

  const method = (rest.method ?? 'GET').toUpperCase();
  if (!SAFE_METHODS.has(method) && !finalHeaders.has('X-CSRF-Token')) {
    const csrfToken = readCookie('tb_csrf');
    if (csrfToken) finalHeaders.set('X-CSRF-Token', csrfToken);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path), {
      ...rest,
      credentials: rest.credentials ?? 'include',
      headers: finalHeaders,
      body: json !== undefined ? JSON.stringify(json) : undefined,
      signal: controller.signal,
    });
  } catch (error) {
    const aborted = controller.signal.aborted;
    throw new ApiError(aborted ? 'The request timed out.' : 'Network request failed.', {
      isNetworkError: !aborted,
      isTimeout: aborted,
    });
  } finally {
    clearTimeout(timeout);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') ?? '';
  const isJson = contentType.includes('application/json');
  const payload = isJson ? await response.json().catch(() => null) : await response.text();

  if (!response.ok) {
    const detail =
      extractDetail(payload) ??
      `The service returned an unexpected response (HTTP ${response.status}).`;
    throw new ApiError(detail, { status: response.status, detail });
  }

  return payload as T;
}
