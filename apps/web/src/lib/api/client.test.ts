import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError, apiRequest } from '@/lib/api/client';
import { PATIENT_KEY_STORAGE } from '@/lib/api/config';

function jsonResponse(body: unknown, init: { status?: number } = {}) {
  return new Response(JSON.stringify(body), {
    status: init.status ?? 200,
    headers: { 'content-type': 'application/json' },
  });
}

describe('apiRequest', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('builds a URL against the configured base and returns parsed JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    const result = await apiRequest<{ ok: boolean }>('/api/v1/trials');
    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/trials'),
      expect.objectContaining({ headers: expect.any(Headers) }),
    );
  });

  it('attaches the patient key only when patientAuth is requested', async () => {
    window.sessionStorage.setItem(PATIENT_KEY_STORAGE, 'secret-key');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/api/v1/patients/abc', { patientAuth: true });
    const authHeaders = fetchMock.mock.calls[0][1].headers as Headers;
    expect(authHeaders.get('X-Patient-API-Key')).toBe('secret-key');

    fetchMock.mockClear();
    await apiRequest('/api/v1/trials');
    const publicHeaders = fetchMock.mock.calls[0][1].headers as Headers;
    expect(publicHeaders.get('X-Patient-API-Key')).toBeNull();
  });

  it('never puts credentials in the URL', async () => {
    window.sessionStorage.setItem(PATIENT_KEY_STORAGE, 'secret-key');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/api/v1/patients/abc', { patientAuth: true });
    expect(String(fetchMock.mock.calls[0][0])).not.toContain('secret-key');
  });

  it('maps a JSON error with a detail string to an ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'Matching is disabled.' }, { status: 503 })),
    );

    await expect(apiRequest('/api/v1/patients/abc/match')).rejects.toMatchObject({
      status: 503,
      detail: 'Matching is disabled.',
    });
  });

  it('surfaces the first message of a FastAPI validation error array', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: [{ loc: ['body'], msg: 'field required', type: 'value_error' }] }, { status: 422 }),
      ),
    );

    const error = await apiRequest('/api/v1/patients').catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).detail).toBe('field required');
    expect((error as ApiError).status).toBe(422);
  });

  it('classifies a network failure without leaking patient values', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('boom')));

    const error = await apiRequest('/api/v1/patients/abc', { patientAuth: true }).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).isNetworkError).toBe(true);
    expect((error as ApiError).detail).not.toContain('boom');
  });

  it('returns undefined for an empty 204 response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(apiRequest('/api/v1/patients/abc')).resolves.toBeUndefined();
  });
});

describe('ApiError.title', () => {
  it('gives tailored headlines for auth, missing and disabled states', () => {
    expect(new ApiError('x', { status: 403 }).title).toMatch(/not authorised/i);
    expect(new ApiError('x', { status: 404 }).title).toMatch(/could not find/i);
    expect(new ApiError('x', { status: 503 }).title).toMatch(/unavailable/i);
    expect(new ApiError('x', { isTimeout: true }).title).toMatch(/timed out/i);
  });
});
