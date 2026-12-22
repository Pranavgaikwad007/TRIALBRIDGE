/**
 * Minimal client-side state store backed by Web Storage.
 *
 * TrialBridge has no user-account backend yet, so a small amount of state
 * (the patient-data session and a few "local only" lists such as saved trials
 * and recent searches) lives in the browser. This module centralises that
 * access so components can subscribe to changes instead of each keeping its own
 * copy.
 *
 * Privacy: only identifiers and *user-chosen* shortcuts are stored. Medical
 * facts are never persisted in the browser — they live on the backend behind
 * the patient-data scope.
 */

'use client';

type Listener = () => void;

const listeners = new Map<string, Set<Listener>>();

/** Notify every subscriber of a storage key that its value changed. */
export function emitChange(key: string): void {
  const group = listeners.get(key);
  if (!group) return;
  group.forEach((listener) => listener());
}

/** Subscribe to changes for a storage key. Returns an unsubscribe function. */
export function subscribe(key: string, listener: Listener): () => void {
  let group = listeners.get(key);
  if (!group) {
    group = new Set();
    listeners.set(key, group);
  }
  group.add(listener);
  return () => {
    group?.delete(listener);
  };
}

function storage(kind: 'local' | 'session'): Storage | null {
  if (typeof window === 'undefined') return null;
  try {
    return kind === 'local' ? window.localStorage : window.sessionStorage;
  } catch {
    return null;
  }
}

/**
 * Parse cache. `useSyncExternalStore` requires `getSnapshot` to return a
 * referentially stable value while the underlying data is unchanged, so we cache
 * the parsed result keyed by the raw stored string.
 */
const jsonCache = new Map<string, { raw: string | null; value: unknown }>();

/** Read and JSON-parse a stored value, returning `fallback` on any failure. */
export function readJson<T>(key: string, fallback: T, kind: 'local' | 'session' = 'local'): T {
  const store = storage(kind);
  if (!store) return fallback;

  let raw: string | null;
  try {
    raw = store.getItem(key);
  } catch {
    return fallback;
  }

  const cached = jsonCache.get(key);
  if (cached && cached.raw === raw) return cached.value as T;

  let value: T;
  try {
    value = raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    value = fallback;
  }
  jsonCache.set(key, { raw, value });
  return value;
}

/** Serialise and persist a value, then notify subscribers. */
export function writeJson(
  key: string,
  value: unknown,
  kind: 'local' | 'session' = 'local',
): void {
  const store = storage(kind);
  if (!store) return;
  try {
    if (value === null || value === undefined) store.removeItem(key);
    else store.setItem(key, JSON.stringify(value));
  } catch {
    /* quota or private mode — state stays in-memory for this render */
  }
  emitChange(key);
}

/** Read a plain string, returning `null` when absent. */
export function readString(key: string, kind: 'local' | 'session' = 'session'): string | null {
  const store = storage(kind);
  if (!store) return null;
  try {
    return store.getItem(key);
  } catch {
    return null;
  }
}

/** Persist a plain string (or clear it when `null`) and notify subscribers. */
export function writeString(
  key: string,
  value: string | null,
  kind: 'local' | 'session' = 'session',
): void {
  const store = storage(kind);
  if (!store) return;
  try {
    if (value === null) store.removeItem(key);
    else store.setItem(key, value);
  } catch {
    /* ignore */
  }
  emitChange(key);
}
