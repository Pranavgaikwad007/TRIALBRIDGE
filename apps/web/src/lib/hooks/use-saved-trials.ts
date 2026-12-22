'use client';

import { SAVED_TRIALS_STORAGE } from '@/lib/api/config';
import { useLocalList } from './use-local-list';

/**
 * A trial the person chose to keep.
 *
 * The backend has no saved-trials endpoint, so this is intentionally a
 * browser-local bookmark: it stores a display snapshot plus the registry
 * identifiers needed to re-open the authoritative record. Status shown here is
 * the registry status at the time of saving — the detail page always re-reads
 * the live record.
 */
export interface SavedTrial {
  registryId: string;
  registrySource: string;
  title: string;
  conditions: string[];
  recruitmentStatus: string;
  studyPhase: string | null;
  countries: string[];
  registryLastUpdatedRaw: string | null;
  sourceUrl: string;
  savedAt: string;
}

const idOf = (trial: SavedTrial) => `${trial.registrySource}:${trial.registryId}`;

export function useSavedTrials() {
  const list = useLocalList<SavedTrial>({
    key: SAVED_TRIALS_STORAGE,
    max: 100,
    idOf,
  });

  return {
    savedTrials: list.items,
    saveTrial: list.add,
    removeTrial: list.remove,
    clearSavedTrials: list.clear,
    isSaved: (registrySource: string, registryId: string) =>
      list.has(`${registrySource}:${registryId}`),
  };
}

export const savedTrialId = idOf;
