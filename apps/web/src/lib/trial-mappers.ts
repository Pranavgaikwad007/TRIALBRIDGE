/**
 * Mappers from the various backend/search shapes into one display shape so a
 * single `TrialCard` can render listing, search, saved and dashboard results.
 */

import type { SavedTrial } from '@/lib/hooks/use-saved-trials';
import type {
  HybridSearchResult,
  SemanticSearchResult,
  TrialSummary,
} from '@/types/api';

export interface TrialCardData {
  registryId: string;
  registrySource: string;
  title: string;
  conditions: string[];
  recruitmentStatus: string;
  studyPhase: string | null;
  locations: string[];
  countries: string[];
  briefSummary: string | null;
  registryLastUpdatedRaw: string | null;
  registryLastUpdatedDate: string | null;
  sourceUrl: string;
  distanceKm?: number | null;
}

export function trialSummaryToCard(trial: TrialSummary): TrialCardData {
  return {
    registryId: trial.registry_id,
    registrySource: trial.registry_source,
    title: trial.brief_title ?? trial.official_title,
    conditions: trial.conditions ?? [],
    recruitmentStatus: trial.recruitment_status,
    studyPhase: trial.study_phase,
    locations: [],
    countries: trial.countries ?? [],
    briefSummary: trial.brief_summary,
    registryLastUpdatedRaw: trial.registry_last_updated_raw,
    registryLastUpdatedDate: null,
    sourceUrl: trial.registry_url,
  };
}

export function searchResultToCard(result: SemanticSearchResult | HybridSearchResult): TrialCardData {
  return {
    registryId: result.registry_id,
    registrySource: result.registry_source,
    title: result.title,
    conditions: result.conditions ?? [],
    recruitmentStatus: result.recruitment_status,
    studyPhase: result.study_phase,
    locations: result.locations ?? [],
    countries: result.countries ?? [],
    briefSummary: result.brief_summary,
    registryLastUpdatedRaw: result.registry_last_updated_raw,
    registryLastUpdatedDate: result.registry_last_updated_date,
    sourceUrl: result.source_url,
    distanceKm: 'distance_km' in result ? result.distance_km : null,
  };
}

export function savedTrialToCard(trial: SavedTrial): TrialCardData {
  return {
    registryId: trial.registryId,
    registrySource: trial.registrySource,
    title: trial.title,
    conditions: trial.conditions ?? [],
    recruitmentStatus: trial.recruitmentStatus,
    studyPhase: trial.studyPhase,
    locations: [],
    countries: trial.countries ?? [],
    briefSummary: null,
    registryLastUpdatedRaw: trial.registryLastUpdatedRaw,
    registryLastUpdatedDate: null,
    sourceUrl: trial.sourceUrl,
  };
}
