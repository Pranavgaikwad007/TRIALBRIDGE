/**
 * Typed helpers for Phase 08 authentication, session, consent, and privacy routes.
 *
 * Security note: Browser sessions rely on HttpOnly, SameSite cookies set by the
 * backend plus a double-submit `X-CSRF-Token` header attached automatically by
 * `apiRequest`. No long-lived tokens are stored in `localStorage`.
 */

import { apiRequest } from './client';

export interface AuthUser {
  id: string;
  email: string;
  display_name: string | null;
  role: 'PATIENT' | 'ADMIN' | 'CLINICAL_RESEARCHER' | 'SYSTEM_SERVICE' | string;
  is_active: boolean;
  email_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in_seconds: number;
  csrf_token: string;
  user: AuthUser;
  verification_token_preview?: string | null;
}

export interface SessionInfo {
  id: string;
  user_agent_summary: string | null;
  issued_at: string;
  expires_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  is_current: boolean;
}

export type ConsentPurpose =
  | 'PRIVACY_POLICY'
  | 'TERMS_OF_SERVICE'
  | 'MEDICAL_DATA_PROCESSING'
  | 'RESEARCH_SHARING';

export interface ConsentStateSummary {
  purpose: ConsentPurpose;
  granted: boolean;
  version: string | null;
  recorded_at: string | null;
  explanation: string;
  withdrawal_effect: string;
}

export interface ConsentRecord {
  id: string;
  purpose: ConsentPurpose | string;
  version: string;
  granted: boolean;
  explanation: string | null;
  recorded_at: string;
}

export interface DeletionRequest {
  id: string;
  user_id: string;
  status: string;
  reason: string | null;
  retention_note: string;
  created_at: string;
  completed_at: string | null;
}

export function registerAccount(payload: {
  email: string;
  password: string;
  display_name?: string;
  privacy_policy_accepted: boolean;
  terms_accepted: boolean;
  medical_data_processing_consent: boolean;
}) {
  return apiRequest<AuthTokenResponse>('/api/v1/auth/register', {
    method: 'POST',
    json: payload,
  });
}

export function loginAccount(payload: { email: string; password: string }) {
  return apiRequest<AuthTokenResponse>('/api/v1/auth/login', {
    method: 'POST',
    json: payload,
  });
}

export function logoutAccount() {
  return apiRequest<void>('/api/v1/auth/logout', { method: 'POST' });
}

export function getMe(signal?: AbortSignal) {
  return apiRequest<AuthUser>('/api/v1/auth/me', { signal });
}

export function listSessions(signal?: AbortSignal) {
  return apiRequest<SessionInfo[]>('/api/v1/auth/sessions', { signal });
}

export function revokeSession(sessionId: string) {
  return apiRequest<void>(`/api/v1/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
}

export function changePassword(payload: { current_password: string; new_password: string }) {
  return apiRequest<void>('/api/v1/auth/password/change', {
    method: 'POST',
    json: payload,
  });
}

export function requestPasswordReset(email: string) {
  return apiRequest<{ message: string; reset_token_preview?: string | null }>(
    '/api/v1/auth/password-reset/request',
    { method: 'POST', json: { email } },
  );
}

export function confirmPasswordReset(payload: { token: string; new_password: string }) {
  return apiRequest<void>('/api/v1/auth/password-reset/confirm', {
    method: 'POST',
    json: payload,
  });
}

export function getConsentStates(signal?: AbortSignal) {
  return apiRequest<ConsentStateSummary[]>('/api/v1/consent', { signal });
}

export function updateConsent(payload: {
  purpose: ConsentPurpose;
  granted: boolean;
  version?: string;
}) {
  return apiRequest<ConsentRecord>('/api/v1/consent', {
    method: 'POST',
    json: payload,
  });
}

export function requestAccountDeletion(reason?: string) {
  return apiRequest<DeletionRequest>('/api/v1/auth/account/deletion-requests', {
    method: 'POST',
    json: { reason },
  });
}

export function listDeletionRequests(signal?: AbortSignal) {
  return apiRequest<DeletionRequest[]>('/api/v1/auth/account/deletion-requests', { signal });
}
