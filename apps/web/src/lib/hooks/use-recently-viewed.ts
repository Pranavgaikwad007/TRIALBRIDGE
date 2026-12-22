'use client';

import { RECENTLY_VIEWED_STORAGE } from '@/lib/api/config';
import { useLocalList } from './use-local-list';

export interface RecentlyViewedTrial {
  registryId: string;
  registrySource: string;
  title: string;
  conditions: string[];
  recruitmentStatus: string;
  viewedAt: string;
}

const idOf = (trial: RecentlyViewedTrial) => `${trial.registrySource}:${trial.registryId}`;

export function useRecentlyViewed() {
  const list = useLocalList<RecentlyViewedTrial>({
    key: RECENTLY_VIEWED_STORAGE,
    max: 12,
    idOf,
  });

  return {
    recentlyViewed: list.items,
    recordView: list.add,
    clearRecentlyViewed: list.clear,
  };
}
