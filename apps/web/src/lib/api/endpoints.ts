/**
 * Typed endpoint helpers. Each function maps 1:1 to an existing backend route;
 * no response is ever fabricated on the client.
 */

import type {
  HealthResponse,
  HybridSearchResponse,
  MatchEvaluationDetail,
  PaginatedResponse,
  PatientMatchHistory,
  PatientMatchRequest,
  PatientMatchResponse,
  PatientProfileCreate,
  PatientProfileDetail,
  RegistryStatusResponse,
  SemanticSearchResponse,
  TrialDetail,
  TrialEligibilityCriteria,
  TrialSummary,
} from '@/types/api';
import { apiRequest } from './client';
import { toQueryString } from '@/lib/utils';

/* ------------------------------------------------------------------ */
/* Platform                                                            */
/* ------------------------------------------------------------------ */

export function getHealth(signal?: AbortSignal) {
  return apiRequest<HealthResponse>('/health', { signal });
}

export function getRegistryStatuses(signal?: AbortSignal) {
  return apiRequest<RegistryStatusResponse[]>('/api/v1/registries/status', { signal });
}

/* ------------------------------------------------------------------ */
/* Trials                                                              */
/* ------------------------------------------------------------------ */

export interface TrialListParams {
  q?: string;
  status?: string;
  country?: string;
  city?: string;
  condition?: string;
  phase?: string;
  study_type?: string;
  registry_source?: string;
  page?: number;
  page_size?: number;
}

/** Paginated trial listing / keyword search (`GET /api/v1/trials`). */
export function listTrials(params: TrialListParams = {}, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<TrialSummary>>(
    `/api/v1/trials${toQueryString({ ...params })}`,
    { signal },
  );
}

/** Keyword search (`GET /api/v1/trials/search`). */
export function searchTrials(params: TrialListParams = {}, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<TrialSummary>>(
    `/api/v1/trials/search${toQueryString({ ...params })}`,
    { signal },
  );
}

export function getTrial(registryId: string, registrySource?: string, signal?: AbortSignal) {
  return apiRequest<TrialDetail>(
    `/api/v1/trials/${encodeURIComponent(registryId)}${toQueryString({ registry_source: registrySource })}`,
    { signal },
  );
}

export function getTrialEligibilityCriteria(
  registryId: string,
  options: { registrySource?: string; useLlm?: boolean } = {},
  signal?: AbortSignal,
) {
  return apiRequest<TrialEligibilityCriteria>(
    `/api/v1/trials/${encodeURIComponent(registryId)}/eligibility-criteria${toQueryString({
      registry_source: options.registrySource,
      use_llm: options.useLlm,
    })}`,
    { signal },
  );
}

/* ------------------------------------------------------------------ */
/* Search (semantic + hybrid)                                          */
/* ------------------------------------------------------------------ */

export interface SearchParams {
  q: string;
  limit?: number;
  status?: string;
  country?: string;
  city?: string;
  phase?: string;
  condition?: string;
}

export function semanticSearch(params: SearchParams, signal?: AbortSignal) {
  return apiRequest<SemanticSearchResponse>(`/api/v1/search/semantic${toQueryString({ ...params })}`, {
    signal,
  });
}

export function hybridSearch(params: SearchParams, signal?: AbortSignal) {
  return apiRequest<HybridSearchResponse>(`/api/v1/search/hybrid${toQueryString({ ...params })}`, {
    signal,
  });
}

/* ------------------------------------------------------------------ */
/* Patients (patient-data scope: X-Patient-API-Key)                    */
/* ------------------------------------------------------------------ */

export function createPatient(payload: PatientProfileCreate, signal?: AbortSignal) {
  return apiRequest<PatientProfileDetail>('/api/v1/patients', {
    method: 'POST',
    json: payload,
    patientAuth: true,
    signal,
  });
}

export function getPatient(patientId: string, signal?: AbortSignal) {
  return apiRequest<PatientProfileDetail>(`/api/v1/patients/${encodeURIComponent(patientId)}`, {
    patientAuth: true,
    signal,
  });
}

export function matchPatient(
  patientId: string,
  payload: PatientMatchRequest = {},
  signal?: AbortSignal,
) {
  return apiRequest<PatientMatchResponse>(
    `/api/v1/patients/${encodeURIComponent(patientId)}/match`,
    { method: 'POST', json: payload, patientAuth: true, signal },
  );
}

export function listPatientMatches(
  patientId: string,
  options: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
) {
  return apiRequest<PatientMatchHistory>(
    `/api/v1/patients/${encodeURIComponent(patientId)}/matches${toQueryString({ ...options })}`,
    { patientAuth: true, signal },
  );
}

export function getMatchEvaluation(evaluationId: string, signal?: AbortSignal) {
  return apiRequest<MatchEvaluationDetail>(
    `/api/v1/matches/${encodeURIComponent(evaluationId)}`,
    { patientAuth: true, signal },
  );
}
