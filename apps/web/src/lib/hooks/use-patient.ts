'use client';

import { useQuery } from '@tanstack/react-query';

import { getMatchEvaluation, getPatient, listPatientMatches } from '@/lib/api/endpoints';
import { queryKeys } from '@/lib/api/query-keys';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Patient-data queries.
 *
 * All three require the patient-data key, so they stay disabled until a session
 * is connected. Retries are disabled: an unauthorised or missing profile should
 * surface immediately as a clear error state rather than being retried.
 */

export function usePatientProfile() {
  const { patientId, isConnected } = usePatientSession();
  return useQuery({
    queryKey: queryKeys.patients.detail(patientId ?? ''),
    queryFn: ({ signal }) => getPatient(patientId as string, signal),
    enabled: Boolean(isConnected && patientId),
    retry: false,
  });
}

export function usePatientMatchHistory(limit = 20) {
  const { patientId, isConnected } = usePatientSession();
  return useQuery({
    queryKey: queryKeys.matches.history(patientId ?? '', limit),
    queryFn: ({ signal }) => listPatientMatches(patientId as string, { limit }, signal),
    enabled: Boolean(isConnected && patientId),
    retry: false,
  });
}

export function useMatchEvaluation(evaluationId: string) {
  const { isConnected } = usePatientSession();
  return useQuery({
    queryKey: queryKeys.matches.detail(evaluationId),
    queryFn: ({ signal }) => getMatchEvaluation(evaluationId, signal),
    enabled: Boolean(isConnected && evaluationId),
    retry: false,
  });
}
