import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { SAVED_TRIALS_STORAGE } from '@/lib/api/config';
import { useSavedTrials, type SavedTrial } from '@/lib/hooks/use-saved-trials';

function trial(overrides: Partial<SavedTrial> = {}): Omit<SavedTrial, 'savedAt'> {
  return {
    registryId: overrides.registryId ?? 'NCT00000001',
    registrySource: overrides.registrySource ?? 'clinicaltrials_gov',
    title: overrides.title ?? 'A study',
    conditions: overrides.conditions ?? [],
    recruitmentStatus: overrides.recruitmentStatus ?? 'RECRUITING',
    studyPhase: overrides.studyPhase ?? 'PHASE2',
    countries: overrides.countries ?? [],
    registryLastUpdatedRaw: overrides.registryLastUpdatedRaw ?? null,
    sourceUrl: overrides.sourceUrl ?? 'https://example.org',
  };
}

describe('useSavedTrials', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('starts empty', () => {
    const { result } = renderHook(() => useSavedTrials());
    expect(result.current.savedTrials).toEqual([]);
    expect(result.current.isSaved('clinicaltrials_gov', 'NCT00000001')).toBe(false);
  });

  it('saves a trial and persists it locally', () => {
    const { result } = renderHook(() => useSavedTrials());

    act(() => {
      result.current.saveTrial({ ...trial(), savedAt: '2025-01-01T00:00:00Z' });
    });

    expect(result.current.savedTrials).toHaveLength(1);
    expect(result.current.isSaved('clinicaltrials_gov', 'NCT00000001')).toBe(true);
    expect(window.localStorage.getItem(SAVED_TRIALS_STORAGE)).toContain('NCT00000001');
  });

  it('de-duplicates a trial saved twice', () => {
    const { result } = renderHook(() => useSavedTrials());

    act(() => {
      result.current.saveTrial({ ...trial(), savedAt: '2025-01-01T00:00:00Z' });
      result.current.saveTrial({ ...trial({ title: 'Updated' }), savedAt: '2025-01-02T00:00:00Z' });
    });

    expect(result.current.savedTrials).toHaveLength(1);
    expect(result.current.savedTrials[0].title).toBe('Updated');
  });

  it('removes and clears saved trials', () => {
    const { result } = renderHook(() => useSavedTrials());

    act(() => {
      result.current.saveTrial({ ...trial(), savedAt: '2025-01-01T00:00:00Z' });
      result.current.saveTrial({
        ...trial({ registryId: 'NCT00000002' }),
        savedAt: '2025-01-01T00:00:00Z',
      });
    });
    expect(result.current.savedTrials).toHaveLength(2);

    act(() => {
      result.current.removeTrial('clinicaltrials_gov:NCT00000001');
    });
    expect(result.current.savedTrials).toHaveLength(1);

    act(() => {
      result.current.clearSavedTrials();
    });
    expect(result.current.savedTrials).toEqual([]);
  });
});
