'use client';

import { useQuery } from '@tanstack/react-query';

import { getMatchEvaluation, getPatient, listPatientMatches } from '@/lib/api/endpoints';
import { queryKeys } from '@/lib/api/query-keys';
import { useAuth } from '@/lib/hooks/use-auth';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Patient-data queries.
 *
 * Enabled for either an authenticated JWT-cookie user (`useAuth`) or a caller
 * using a legacy/service `X-Patient-API-Key` (`usePatientSession`). Retries are
 * disabled so unauthorised or missing records surface immediately.
 */

export function usePatientProfile() {
  const { isAuthenticated } = useAuth();
  const { patientId, isConnected } = usePatientSession();
  const hasAccess = isAuthenticated || isConnected;
  return useQuery({
    queryKey: queryKeys.patients.detail(patientId ?? ''),
    queryFn: ({ signal }) => getPatient(patientId as string, signal),
    enabled: Boolean(hasAccess && patientId),
    retry: false,
  });
}

export function usePatientMatchHistory(limit = 20) {
  const { isAuthenticated } = useAuth();
  const { patientId, isConnected } = usePatientSession();
  const hasAccess = isAuthenticated || isConnected;
  return useQuery({
    queryKey: queryKeys.matches.history(patientId ?? '', limit),
    queryFn: ({ signal }) => listPatientMatches(patientId as string, { limit }, signal),
    enabled: Boolean(hasAccess && patientId),
    retry: false,
  });
}

export function useMatchEvaluation(evaluationId: string) {
  const { isAuthenticated } = useAuth();
  const { isConnected } = usePatientSession();
  const hasAccess = isAuthenticated || isConnected;
  return useQuery({
    queryKey: queryKeys.matches.detail(evaluationId),
    queryFn: ({ signal }) => getMatchEvaluation(evaluationId, signal),
    enabled: Boolean(hasAccess && evaluationId),
    retry: false,
  });
}
