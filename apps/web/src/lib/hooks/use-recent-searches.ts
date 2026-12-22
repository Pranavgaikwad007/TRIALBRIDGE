'use client';

import { RECENT_SEARCHES_STORAGE } from '@/lib/api/config';
import { useLocalList } from './use-local-list';

export interface RecentSearch {
  query: string;
  searchedAt: string;
}

const idOf = (entry: RecentSearch) => entry.query.trim().toLowerCase();

export function useRecentSearches() {
  const list = useLocalList<RecentSearch>({
    key: RECENT_SEARCHES_STORAGE,
    max: 10,
    idOf,
  });

  return {
    recentSearches: list.items,
    recordSearch: (query: string) => {
      const trimmed = query.trim();
      if (!trimmed) return;
      list.add({ query: trimmed, searchedAt: new Date().toISOString() });
    },
    removeSearch: (query: string) => list.remove(query.trim().toLowerCase()),
    clearRecentSearches: list.clear,
  };
}
