/**
 * Patient-data session.
 *
 * A "session" is the pair (patient-data API key, active patient profile id)
 * required by the backend's `X-Patient-API-Key` scope. It is stored in
 * `sessionStorage` so it clears when the tab closes.
 *
 * The API key is what grants access to the patient-data scope; the patient id
 * identifies *which* profile the workspace is showing. The key may exist before
 * a profile does (during onboarding), so the two are tracked independently.
 *
 * SECURITY LIMITATION: the backend has no per-user identity or authorisation
 * yet, so this is a *development scaffold*, not real authentication. The
 * application treats the presence of a key as "the person has connected patient
 * access" and uses it to gate patient-data routes. Never use real patient
 * information with this build.
 */

'use client';

import { PATIENT_KEY_STORAGE } from './api/config';
import { readString, subscribe, writeString } from './store';

const PATIENT_ID_STORAGE = 'trialbridge.patient_id';

export interface PatientSession {
  /** Patient-data API key (`X-Patient-API-Key`). Required for patient-data calls. */
  apiKey: string | null;
  /** The active patient profile id, once one exists or has been entered. */
  patientId: string | null;
}

export const EMPTY_SESSION: PatientSession = { apiKey: null, patientId: null };

export function getApiKey(): string | null {
  return readString(PATIENT_KEY_STORAGE, 'session');
}

export function getPatientId(): string | null {
  return readString(PATIENT_ID_STORAGE, 'session');
}

/**
 * Snapshot of both session fields.
 *
 * `useSyncExternalStore` requires the snapshot to be referentially stable while
 * the stored values are unchanged, so the composed object is cached keyed by the
 * current pair of strings.
 */
let cachedSession: PatientSession | null = null;
let cachedKey = '\u0000';

export function getSession(): PatientSession {
  const apiKey = getApiKey();
  const patientId = getPatientId();
  const key = `${apiKey ?? ''}\u0000${patientId ?? ''}`;
  if (cachedSession && cachedKey === key) return cachedSession;
  cachedSession = { apiKey, patientId };
  cachedKey = key;
  return cachedSession;
}

export function setApiKey(apiKey: string | null): void {
  writeString(PATIENT_KEY_STORAGE, apiKey, 'session');
}

export function setPatientId(patientId: string | null): void {
  writeString(PATIENT_ID_STORAGE, patientId, 'session');
}

export function clearSession(): void {
  writeString(PATIENT_KEY_STORAGE, null, 'session');
  writeString(PATIENT_ID_STORAGE, null, 'session');
}

/** Subscribe to any change in the session (either field). */
export function subscribeSession(listener: () => void): () => void {
  const unsubKey = subscribe(PATIENT_KEY_STORAGE, listener);
  const unsubId = subscribe(PATIENT_ID_STORAGE, listener);
  return () => {
    unsubKey();
    unsubId();
  };
}
