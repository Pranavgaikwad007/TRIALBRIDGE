/**
 * Typed endpoint helpers. Each function maps 1:1 to an existing backend route;
 * no response is ever fabricated on the client.
 */

import type {
  HealthResponse,
  HybridSearchResponse,
  MatchEvaluationDetail,
  NearbySites,
  PaginatedResponse,
  PatientMatchHistory,
  PatientMatchRequest,
  PatientMatchResponse,
  PatientProfileCreate,
  PatientProfileDetail,
  RegistryStatusResponse,
  ResearchSite,
  SemanticSearchResponse,
  SiteTrials,
  SiteVerificationStateInfo,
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
  state?: string;
  phase?: string;
  condition?: string;
  /**
   * Optional proximity origin. When supplied with `radius_km`, results gain a
   * `distance_km` value from the nearest known site. Distance never overrides
   * clinical relevance; it only ranks/filters within the existing result set.
   */
  latitude?: number;
  longitude?: number;
  radius_km?: number;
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
/* Research centres (sites)                                            */
/* ------------------------------------------------------------------ */

export interface SiteListParams {
  city?: string;
  state?: string;
  country?: string;
  postal_code?: string;
  registry_source?: string;
  /** Trial-level recruitment status (does not confirm centre availability). */
  status?: string;
  phase?: string;
  verification_status?: string;
  has_coordinates?: boolean;
  page?: number;
  page_size?: number;
}

/** Paginated research-centre listing (`GET /api/v1/sites`). */
export function listSites(params: SiteListParams = {}, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<ResearchSite>>(
    `/api/v1/sites${toQueryString({ ...params })}`,
    { signal },
  );
}

export interface NearbySitesParams {
  latitude: number;
  longitude: number;
  radius_km?: number;
  limit?: number;
  city?: string;
  state?: string;
  country?: string;
  status?: string;
  phase?: string;
  verification_status?: string;
}

/**
 * Research centres within a radius of explicit coordinates
 * (`GET /api/v1/sites/nearby`). Distances are returned in kilometres.
 */
export function getNearbySites(params: NearbySitesParams, signal?: AbortSignal) {
  return apiRequest<NearbySites>(`/api/v1/sites/nearby${toQueryString({ ...params })}`, { signal });
}

/** A single research centre (`GET /api/v1/sites/{site_id}`). */
export function getSite(siteId: string, signal?: AbortSignal) {
  return apiRequest<ResearchSite>(`/api/v1/sites/${encodeURIComponent(siteId)}`, { signal });
}

/** Trials associated with a research centre (`GET /api/v1/sites/{site_id}/trials`). */
export function getSiteTrials(siteId: string, signal?: AbortSignal) {
  return apiRequest<SiteTrials>(`/api/v1/sites/${encodeURIComponent(siteId)}/trials`, { signal });
}

/** Research centres for a trial (`GET /api/v1/trials/{registry_id}/sites`). */
export function getTrialSites(registryId: string, signal?: AbortSignal) {
  return apiRequest<ResearchSite[]>(
    `/api/v1/trials/${encodeURIComponent(registryId)}/sites`,
    { signal },
  );
}

/** Meanings of the site verification states (`GET /api/v1/sites/verification-states`). */
export function getSiteVerificationStates(signal?: AbortSignal) {
  return apiRequest<SiteVerificationStateInfo[]>('/api/v1/sites/verification-states', { signal });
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
