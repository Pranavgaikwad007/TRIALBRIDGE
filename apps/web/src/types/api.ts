/**
 * Typed mirrors of the TrialBridge FastAPI response schemas.
 *
 * These types are intentionally hand-written (rather than generated) so the
 * frontend stays explicit about the fields it consumes and can add display-only
 * helpers without pulling in the whole backend surface. Field names match the
 * FastAPI/Pydantic JSON exactly.
 */

/* ------------------------------------------------------------------ */
/* Shared                                                              */
/* ------------------------------------------------------------------ */

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: string;
}

export interface SyncRunSummary {
  id: string;
  registry_code: string;
  status: string;
  query_params: Record<string, unknown>;
  started_at: string;
  completed_at: string | null;
  fetched_count: number;
  inserted_count: number;
  updated_count: number;
  unchanged_count: number;
  failed_count: number;
  pages_fetched: number;
  error_message: string | null;
}

export interface RegistryStatusResponse {
  code: string;
  display_name: string;
  base_url: string;
  integration_status: string;
  is_enabled: boolean;
  notes: string | null;
  trial_count: number;
  last_successful_sync_at: string | null;
  last_sync_attempt_at: string | null;
  last_error_message: string | null;
  latest_run: SyncRunSummary | null;
}

/* ------------------------------------------------------------------ */
/* Trials                                                              */
/* ------------------------------------------------------------------ */

export interface TrialFreshnessResponse {
  status: 'FRESH' | 'NEEDS_REVALIDATION' | 'STALE' | 'SOURCE_UNAVAILABLE';
  explanation: string;
  registry_last_updated_date: string | null;
  registry_last_updated_raw: string | null;
  last_checked_at: string;
  last_successful_ingestion_at: string;
  data_source: string;
  source_url: string;
  source_available: boolean;
}

export interface TrialSummary {
  id: string;
  registry_source: string;
  registry_id: string;
  official_title: string;
  brief_title: string | null;
  brief_summary: string | null;
  conditions: string[];
  study_type: string | null;
  study_phase: string | null;
  phases: string[];
  recruitment_status: string;
  raw_status: string | null;
  countries: string[];
  location_count: number;
  hospital_availability_note: string;
  start_date_raw: string | null;
  completion_date_raw: string | null;
  registry_last_updated_raw: string | null;
  last_fetched_at: string;
  registry_url: string;
  freshness: TrialFreshnessResponse | null;
}

export interface ContactInfo {
  name: string | null;
  role: string | null;
  phone: string | null;
  phone_ext: string | null;
  email: string | null;
}

export interface TrialLocation {
  id: string;
  site_key: string | null;
  facility_name: string | null;
  address_lines: string[];
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string | null;
  latitude: number | null;
  longitude: number | null;
  registry_site_status: string | null;
  hospital_availability_status: string;
  availability_verified_at: string | null;
  verification_status: string;
  verification_method: string | null;
  verification_source: string | null;
  verified_at: string | null;
  registry_source: string | null;
  source_url: string | null;
  registry_last_updated_date: string | null;
  geocode_status: string;
  contacts: ContactInfo[];
}

export interface TrialStatusHistoryEntry {
  id: string;
  previous_status: string | null;
  new_status: string;
  registry_last_updated_date: string | null;
  note: string | null;
  changed_at: string;
}

export interface TrialChangeHistoryEntry {
  id: string;
  field_name: string;
  change_type: string;
  previous_value: unknown;
  new_value: unknown;
  registry_last_updated_date: string | null;
  detected_at: string;
}

export interface TrialSource {
  id: string;
  registry_code: string;
  registry_id: string;
  source_url: string;
  is_primary: boolean;
  source_last_updated_date: string | null;
  first_seen_at: string;
  last_seen_at: string;
}

export interface TrialDetail {
  id: string;
  registry_source: string;
  registry_id: string;
  secondary_ids: Record<string, unknown>[];
  official_title: string;
  brief_title: string | null;
  brief_summary: string | null;
  detailed_description: string | null;
  conditions: string[];
  keywords: string[];
  interventions: Record<string, unknown>[];
  study_type: string | null;
  study_phase: string | null;
  phases: string[];
  recruitment_status: string;
  raw_status: string | null;
  why_stopped: string | null;
  eligibility_criteria_raw: string | null;
  inclusion_criteria: string[];
  exclusion_criteria: string[];
  sex: string | null;
  minimum_age: string | null;
  maximum_age: string | null;
  healthy_volunteers: boolean | null;
  std_ages: string[];
  enrollment_count: number | null;
  enrollment_type: string | null;
  lead_sponsor_name: string | null;
  lead_sponsor_class: string | null;
  collaborators: Record<string, unknown>[];
  central_contacts: ContactInfo[];
  overall_officials: Record<string, unknown>[];
  start_date: string | null;
  start_date_raw: string | null;
  start_date_type: string | null;
  primary_completion_date: string | null;
  primary_completion_date_raw: string | null;
  primary_completion_date_type: string | null;
  completion_date: string | null;
  completion_date_raw: string | null;
  completion_date_type: string | null;
  registry_first_posted_date: string | null;
  registry_last_updated_date: string | null;
  registry_last_updated_raw: string | null;
  registry_status_verified_date: string | null;
  has_results: boolean;
  registry_url: string;
  last_fetched_at: string;
  last_ingested_at: string;
  content_hash: string;
  locations: TrialLocation[];
  status_history: TrialStatusHistoryEntry[];
  change_history: TrialChangeHistoryEntry[];
  sources: TrialSource[];
  freshness: TrialFreshnessResponse | null;
}

/* ------------------------------------------------------------------ */
/* Search (semantic + hybrid)                                          */
/* ------------------------------------------------------------------ */

export interface SemanticSearchResult {
  trial_id: string;
  registry_source: string;
  registry_id: string;
  title: string;
  brief_summary: string | null;
  conditions: string[];
  recruitment_status: string;
  study_phase: string | null;
  locations: string[];
  countries: string[];
  similarity_score: number;
  source_url: string;
  registry_last_updated_date: string | null;
  registry_last_updated_raw: string | null;
  freshness: TrialFreshnessResponse | null;
}

export interface SemanticSearchResponse {
  query: string;
  limit: number;
  total: number;
  results: SemanticSearchResult[];
  applied_filters: Record<string, string>;
  similarity_notice: string;
}

export interface RankingExplanation {
  matched_by: string[];
  bm25_rank: number | null;
  semantic_rank: number | null;
  rrf_score: number;
  signal_boost: number;
  signals: Record<string, number>;
  summary: string;
}

export interface HybridSearchResult {
  trial_id: string;
  registry_source: string;
  registry_id: string;
  title: string;
  conditions: string[];
  brief_summary: string | null;
  recruitment_status: string;
  study_phase: string | null;
  locations: string[];
  countries: string[];
  source_url: string;
  registry_last_updated_date: string | null;
  registry_last_updated_raw: string | null;
  distance_km: number | null;
  final_score: number;
  rrf_score: number;
  signal_boost: number;
  bm25_rank: number | null;
  bm25_score: number | null;
  semantic_rank: number | null;
  semantic_similarity: number | null;
  ranking_explanation: RankingExplanation;
  freshness: TrialFreshnessResponse | null;
}

export interface HybridSearchResponse {
  query: string;
  limit: number;
  total: number;
  results: HybridSearchResult[];
  applied_filters: Record<string, string>;
  partial: boolean;
  component_status: Record<string, string>;
  ranking_notice: string;
}

/* ------------------------------------------------------------------ */
/* Eligibility criteria                                                */
/* ------------------------------------------------------------------ */

export interface EligibilityCriterion {
  criterion_id: string;
  classification: 'INCLUSION' | 'EXCLUSION' | string;
  category: string;
  original_text: string;
  normalized_description: string | null;
  operator: string;
  value_min: number | null;
  value_max: number | null;
  value_text: string | null;
  unit: string | null;
  unit_normalized: string | null;
  temporal_condition: string | null;
  entities: Record<string, unknown>;
  confidence: number;
  extraction_method: string;
  requires_review: boolean;
  evidence_ref: Record<string, unknown>;
  extracted_at: string;
}

export interface TrialEligibilityCriteria {
  trial_id: string;
  registry_source: string;
  registry_id: string;
  total: number;
  inclusion_count: number;
  exclusion_count: number;
  requires_review_count: number;
  extraction_version: string | null;
  extracted_at: string | null;
  criteria: EligibilityCriterion[];
  notice: string;
}

/* ------------------------------------------------------------------ */
/* Patient profiles                                                    */
/* ------------------------------------------------------------------ */

export type FactType =
  | 'DEMOGRAPHIC'
  | 'CONDITION'
  | 'MEDICATION'
  | 'TREATMENT'
  | 'PROCEDURE'
  | 'LABORATORY'
  | 'MEDICAL_HISTORY'
  | 'ALLERGY'
  | 'OTHER';

export type FactSource =
  | 'SYNTHETIC'
  | 'PATIENT_REPORTED'
  | 'CAREGIVER_REPORTED'
  | 'CLINICIAN_RECORD'
  | 'LABORATORY_RECORD'
  | 'DISCHARGE_SUMMARY'
  | 'OTHER';

export type FactConfidence = 'CERTAIN' | 'PROBABLE' | 'UNCERTAIN' | 'UNKNOWN';
export type FactStatus = 'ACTIVE' | 'RESOLVED' | 'HISTORICAL' | 'UNKNOWN';

export interface PatientFactCreate {
  fact_type: FactType;
  code?: string | null;
  display?: string | null;
  status?: FactStatus;
  value_numeric?: number | null;
  value_text?: string | null;
  unit?: string | null;
  onset_date?: string | null;
  duration_days?: number | null;
  measured_at?: string | null;
  source: FactSource;
  source_detail?: string | null;
  confidence?: FactConfidence;
  recorded_at?: string | null;
  notes?: string | null;
}

export interface PatientFact extends PatientFactCreate {
  id: string;
  status: FactStatus;
  confidence: FactConfidence;
  unit_normalized: string | null;
  recorded_at: string;
}

export interface PatientProfileCreate {
  external_ref?: string | null;
  display_label?: string | null;
  age_years?: number | null;
  date_of_birth?: string | null;
  sex?: string | null;
  country?: string | null;
  city?: string | null;
  region?: string | null;
  source?: FactSource;
  notes?: string | null;
  facts?: PatientFactCreate[];
}

export interface PatientProfile {
  id: string;
  external_ref: string | null;
  display_label: string | null;
  age_years: number | null;
  date_of_birth: string | null;
  sex: string | null;
  country: string | null;
  city: string | null;
  region: string | null;
  source: string;
  notes: string | null;
  profile_version: number;
  fact_count: number;
  created_at: string;
  updated_at: string;
}

export interface PatientProfileDetail extends PatientProfile {
  facts: PatientFact[];
  notice: string;
}

/* ------------------------------------------------------------------ */
/* Matching                                                            */
/* ------------------------------------------------------------------ */

export type EvaluationOutcome = 'MATCH' | 'DOES_NOT_MATCH' | 'UNKNOWN';

export interface EligibilityEvidence {
  evidence_type: string;
  description: string;
  patient_fact_id: string | null;
  fact_display: string | null;
  source: string | null;
  recorded_at: string | null;
}

export interface CriterionResult {
  criterion_id: string;
  classification: string;
  category: string;
  original_text: string;
  normalized_description: string | null;
  outcome: EvaluationOutcome;
  method: string;
  explanation: string;
  comparison: Record<string, unknown>;
  evidence: EligibilityEvidence[];
}

export interface MissingInformationItem {
  criterion_id: string | null;
  category: string;
  description: string;
}

export interface TrialMatch {
  evaluation_id: string;
  trial_id: string;
  registry_source: string;
  registry_id: string;
  title: string;
  conditions: string[];
  brief_summary: string | null;
  recruitment_status: string;
  study_phase: string | null;
  locations: string[];
  countries: string[];
  source_url: string;
  registry_last_updated_date: string | null;
  registry_last_updated_raw: string | null;
  total_inclusion: number;
  total_exclusion: number;
  match_count: number;
  does_not_match_count: number;
  unknown_count: number;
  summary_message: string;
  retrieval: Record<string, unknown>;
  criteria: CriterionResult[];
  missing_information: MissingInformationItem[];
  evaluated_at: string;
  freshness: TrialFreshnessResponse | null;
}

export interface PatientMatchRequest {
  query?: string | null;
  limit?: number | null;
  country?: string | null;
  city?: string | null;
  phase?: string | null;
  recruitment_status?: string | null;
  condition?: string | null;
  use_llm?: boolean;
}

export interface PatientMatchResponse {
  patient_profile_id: string;
  patient_profile_version: number;
  query: string;
  limit: number;
  applied_filters: Record<string, string>;
  total_trials_evaluated: number;
  results: TrialMatch[];
  missing_information: MissingInformationItem[];
  retrieval_partial: boolean;
  component_status: Record<string, string>;
  generated_at: string;
  notice: string;
}

export interface MatchSummary {
  evaluation_id: string;
  trial_id: string;
  registry_source: string;
  registry_id: string;
  title: string | null;
  recruitment_status: string | null;
  status: string;
  match_count: number;
  does_not_match_count: number;
  unknown_count: number;
  summary_message: string;
  evaluated_at: string;
}

export interface PatientMatchHistory {
  patient_profile_id: string;
  total: number;
  items: MatchSummary[];
  notice: string;
}

export interface MatchEvaluationDetail {
  evaluation_id: string;
  patient_profile_id: string;
  trial_id: string;
  registry_source: string;
  registry_id: string;
  title: string;
  status: string;
  evaluation_version: string;
  patient_profile_version: number;
  search_query: string | null;
  total_inclusion: number;
  total_exclusion: number;
  match_count: number;
  does_not_match_count: number;
  unknown_count: number;
  summary_message: string;
  retrieval: Record<string, unknown>;
  criteria: CriterionResult[];
  missing_information: MissingInformationItem[];
  evaluated_at: string;
  notice: string;
}

/* ------------------------------------------------------------------ */
/* Research centres (sites)                                            */
/* ------------------------------------------------------------------ */

/**
 * How well a research-centre record has been verified.
 *
 * This describes the trustworthiness of the *record*, never participant
 * availability. A registry-reported or verified centre does not mean the
 * hospital has an open place.
 */
export type SiteVerificationStatus =
  | 'UNVERIFIED'
  | 'REGISTRY_REPORTED'
  | 'SOURCE_CONFIRMED'
  | 'MANUALLY_VERIFIED'
  | 'STALE';

export type GeocodeStatus = 'PENDING' | 'OK' | 'UNAVAILABLE' | 'FAILED';

/** Hospital-level participant availability. Always UNVERIFIED unless confirmed. */
export type HospitalAvailabilityStatus =
  | 'UNVERIFIED'
  | 'CONFIRMED_OPEN'
  | 'CONFIRMED_CLOSED'
  | 'WAITLISTED';

export interface ResearchSite {
  id: string;
  trial_id: string;
  site_key: string;
  research_centre_name: string | null;
  facility_name: string | null;
  address_lines: string[];
  /** Single-line address assembled by the backend from the parts above. */
  address: string;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string | null;
  latitude: number | null;
  longitude: number | null;
  has_coordinates: boolean;
  /** Present only when the caller supplied coordinates (e.g. nearby search). */
  distance_km: number | null;
  registry_site_status: string | null;
  hospital_availability_status: HospitalAvailabilityStatus | string;
  availability_verified_at: string | null;
  verification_status: SiteVerificationStatus | string;
  verification_method: string | null;
  verification_source: string | null;
  verified_at: string | null;
  registry_source: string | null;
  source_url: string | null;
  registry_last_updated_date: string | null;
  last_verified_at: string | null;
  geocode_status: GeocodeStatus | string;
  contacts: ContactInfo[];
  availability_notice: string;
}

/** A research centre returned by a radius search — always carries a distance. */
export interface NearbySite extends ResearchSite {
  distance_km: number;
}

export interface NearbySitesMeta {
  latitude: number;
  longitude: number;
  radius_km: number;
  limit: number;
  returned: number;
  total: number;
  sort: string;
}

export interface NearbySites {
  meta: NearbySitesMeta;
  items: NearbySite[];
  applied_filters: Record<string, string>;
  notice: string;
}

export interface SiteTrials {
  site_id: string;
  research_centre_name: string | null;
  address: string;
  verification_status: SiteVerificationStatus | string;
  trials: TrialSummary[];
  notice: string;
}

export interface SiteVerificationStateInfo {
  status: SiteVerificationStatus | string;
  meaning: string;
}
