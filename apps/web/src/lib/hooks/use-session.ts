'use client';

import { useCallback, useSyncExternalStore } from 'react';

import {
  EMPTY_SESSION,
  type PatientSession,
  clearSession,
  getSession,
  setApiKey,
  setPatientId,
  subscribeSession,
} from '@/lib/session';

/**
 * Reactive view of the patient-data session.
 *
 * Uses `useSyncExternalStore` so the server render (which has no storage) and
 * the client render agree on an empty session until hydration, avoiding
 * mismatches.
 */
export function usePatientSession() {
  const session = useSyncExternalStore(subscribeSession, getSession, () => EMPTY_SESSION);

  const connect = useCallback((next: Partial<PatientSession>) => {
    if (next.apiKey !== undefined) setApiKey(next.apiKey);
    if (next.patientId !== undefined) setPatientId(next.patientId);
  }, []);

  const disconnect = useCallback(() => {
    clearSession();
  }, []);

  const selectProfile = useCallback((patientId: string | null) => {
    setPatientId(patientId);
  }, []);

  return {
    session,
    apiKey: session.apiKey,
    patientId: session.patientId,
    /** A patient-data key is present, so patient-data requests can be attempted. */
    isConnected: Boolean(session.apiKey),
    /** An active profile is selected, so profile/matching workspaces can load. */
    hasProfile: Boolean(session.patientId),
    connect,
    disconnect,
    selectProfile,
  };
}
