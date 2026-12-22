'use client';

import { useCallback, useSyncExternalStore } from 'react';

import { coarsenCoordinate, isValidCoordinates } from '@/lib/geo';
import { readJson, subscribe, writeJson } from '@/lib/store';

/**
 * The patient's chosen search location.
 *
 * Privacy rules baked into this hook:
 *  - Using TrialBridge never requires a location. This is entirely opt-in.
 *  - A city/postal-code choice is just a text preference (no coordinates).
 *  - Device coordinates are only requested after an explicit user action and,
 *    when stored, are rounded to a coarse precision (~1 km) rather than keeping
 *    a precise fix. They are used to centre a nearby search, never as evidence of
 *    eligibility.
 */

export const PREFERRED_LOCATION_STORAGE = 'trialbridge.preferred_location';

export type LocationSource = 'city' | 'device';

export interface PreferredLocation {
  /** Human-readable label, e.g. "Mumbai, India" or "Approximate device location". */
  label: string;
  city?: string;
  state?: string;
  country?: string;
  postalCode?: string;
  /** Present only for device-sourced (or geocoded) locations; always coarse. */
  latitude?: number;
  longitude?: number;
  source: LocationSource;
}

function sanitize(value: PreferredLocation): PreferredLocation {
  const next: PreferredLocation = {
    label: value.label,
    city: value.city,
    state: value.state,
    country: value.country,
    postalCode: value.postalCode,
    source: value.source,
  };
  if (isValidCoordinates(value.latitude, value.longitude)) {
    next.latitude = coarsenCoordinate(value.latitude as number);
    next.longitude = coarsenCoordinate(value.longitude as number);
  }
  return next;
}

/** True when a stored value looks like a usable preferred location. */
export function isValidPreferredLocation(value: unknown): value is PreferredLocation {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Partial<PreferredLocation>;
  return (
    typeof candidate.label === 'string' &&
    (candidate.source === 'city' || candidate.source === 'device')
  );
}

export function formatPreferredLocation(location: PreferredLocation | null): string | null {
  if (!location) return null;
  if (location.label.trim()) return location.label.trim();
  const parts = [location.city, location.state, location.country].filter(Boolean);
  return parts.length ? parts.join(', ') : null;
}

/** True when the location can drive distance/radius behaviour. */
export function hasLocationCoordinates(
  location: PreferredLocation | null,
): location is PreferredLocation & { latitude: number; longitude: number } {
  return Boolean(location && isValidCoordinates(location.latitude, location.longitude));
}

/**
 * Build a device-sourced location from a raw geolocation fix, coarsening the
 * coordinates before they are ever persisted.
 */
export function deviceLocationFromCoords(
  latitude: number,
  longitude: number,
  label = 'Approximate device location',
): PreferredLocation {
  return sanitize({ label, latitude, longitude, source: 'device' });
}

/** Build a text-only city/postal location (no coordinates). */
export function cityLocation(input: {
  city?: string;
  state?: string;
  country?: string;
  postalCode?: string;
}): PreferredLocation {
  const parts = [input.city, input.state, input.country]
    .map((part) => part?.trim())
    .filter((part): part is string => Boolean(part));
  return {
    label: parts.join(', '),
    city: input.city?.trim() || undefined,
    state: input.state?.trim() || undefined,
    country: input.country?.trim() || undefined,
    postalCode: input.postalCode?.trim() || undefined,
    source: 'city',
  };
}

const EMPTY = null;

let cached: PreferredLocation | null = null;
let cachedRaw: string | null | undefined;

function getSnapshot(): PreferredLocation | null {
  const stored = readJson<PreferredLocation | null>(PREFERRED_LOCATION_STORAGE, EMPTY, 'local');
  const raw = JSON.stringify(stored ?? null);
  if (cachedRaw === raw) return cached;
  cached = isValidPreferredLocation(stored) ? sanitize(stored) : null;
  cachedRaw = raw;
  return cached;
}

/**
 * Reactive, persisted preferred location.
 *
 * Returns `null` when the person has not chosen a location — using the app does
 * not require one.
 */
export function usePreferredLocation() {
  const location = useSyncExternalStore(
    useCallback((listener: () => void) => subscribe(PREFERRED_LOCATION_STORAGE, listener), []),
    getSnapshot,
    () => EMPTY,
  );

  const setLocation = useCallback((next: PreferredLocation) => {
    writeJson(PREFERRED_LOCATION_STORAGE, sanitize(next), 'local');
  }, []);

  const clearLocation = useCallback(() => {
    writeJson(PREFERRED_LOCATION_STORAGE, null, 'local');
  }, []);

  return {
    location,
    setLocation,
    clearLocation,
    hasCoordinates: hasLocationCoordinates(location),
  };
}
