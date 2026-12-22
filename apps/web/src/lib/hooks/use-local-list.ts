'use client';

import { useCallback, useMemo, useSyncExternalStore } from 'react';

import { readJson, subscribe, writeJson } from '@/lib/store';

/**
 * A reactive list persisted in Web Storage.
 *
 * Used for the browser-local shortcuts (saved trials, recent searches, recently
 * viewed trials). Values are de-duplicated by id, newest first, and trimmed to
 * `max` entries.
 */
export interface LocalListOptions<T> {
  key: string;
  storage?: 'local' | 'session';
  max?: number;
  idOf: (item: T) => string;
}

const EMPTY: never[] = [];

export function useLocalList<T>({ key, storage = 'local', max = 50, idOf }: LocalListOptions<T>) {
  const getSnapshot = useCallback(() => readJson<T[]>(key, EMPTY as unknown as T[], storage), [
    key,
    storage,
  ]);

  const items = useSyncExternalStore(
    useCallback((listener: () => void) => subscribe(key, listener), [key]),
    getSnapshot,
    () => EMPTY as unknown as T[],
  );

  const add = useCallback(
    (item: T) => {
      const current = readJson<T[]>(key, EMPTY as unknown as T[], storage);
      const id = idOf(item);
      const next = [item, ...current.filter((existing) => idOf(existing) !== id)].slice(0, max);
      writeJson(key, next, storage);
    },
    [key, storage, max, idOf],
  );

  const remove = useCallback(
    (id: string) => {
      const current = readJson<T[]>(key, EMPTY as unknown as T[], storage);
      writeJson(
        key,
        current.filter((item) => idOf(item) !== id),
        storage,
      );
    },
    [key, storage, idOf],
  );

  const clear = useCallback(() => {
    writeJson(key, null, storage);
  }, [key, storage]);

  const ids = useMemo(() => new Set(items.map(idOf)), [items, idOf]);

  return {
    items,
    add,
    remove,
    clear,
    has: (id: string) => ids.has(id),
  };
}
