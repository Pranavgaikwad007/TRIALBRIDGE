/**
 * Geographic helpers for research-centre discovery.
 *
 * All distances are in kilometres and every coordinate is treated as an
 * *explicit* value supplied by the user or the registry — the client never
 * invents a location, and never derives one from the device's IP address.
 * These functions are pure so they can be reasoned about and tested directly.
 */

import type { Tone } from '@/lib/trials';
import type { ContactInfo, ResearchSite, SiteVerificationStatus } from '@/types/api';

export const EARTH_RADIUS_KM = 6371.0088;

/** Radius choices offered in the UI. Values are kilometres. */
export const RADIUS_OPTIONS = [10, 25, 50, 100, 250] as const;

export const DEFAULT_RADIUS_KM = 50;
export const MAX_RADIUS_KM = 500;

/** Coordinates are stored/transmitted with this precision (~1.1 km) to keep
 * any persisted patient location coarse. */
export const COARSE_COORDINATE_PRECISION = 2;

export function isValidLatitude(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= -90 && value <= 90;
}

export function isValidLongitude(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= -180 && value <= 180;
}

export function isValidCoordinates(latitude: unknown, longitude: unknown): boolean {
  return isValidLatitude(latitude) && isValidLongitude(longitude);
}

/** Two points on the sphere, in kilometres (Haversine). */
export function haversineKm(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number,
): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.min(1, Math.sqrt(a)));
}

/** Clamp a radius to the supported range, falling back to the default. */
export function clampRadiusKm(radius: number | null | undefined): number {
  if (radius === null || radius === undefined || !Number.isFinite(radius) || radius <= 0) {
    return DEFAULT_RADIUS_KM;
  }
  return Math.min(radius, MAX_RADIUS_KM);
}

/** Round a coordinate to a coarse precision (~1.1 km) for privacy-preserving storage. */
export function coarsenCoordinate(value: number, precision = COARSE_COORDINATE_PRECISION): number {
  const factor = 10 ** precision;
  return Math.round(value * factor) / factor;
}

/** Human-readable distance, e.g. `450 m`, `3.4 km`, `120 km`. */
export function formatDistanceKm(km: number | null | undefined): string | null {
  if (km === null || km === undefined || !Number.isFinite(km) || km < 0) return null;
  if (km < 1) return `${Math.round(km * 1000)} m`;
  if (km < 10) return `${km.toFixed(1)} km`;
  return `${Math.round(km)} km`;
}

export interface SiteCoordinates {
  latitude: number | null;
  longitude: number | null;
}

/** True when a site carries usable (in-range) coordinates. */
export function hasUsableCoordinates(site: SiteCoordinates): boolean {
  return isValidCoordinates(site.latitude, site.longitude);
}

export function siteDisplayName(site: Pick<ResearchSite, 'research_centre_name' | 'facility_name'>): string {
  return site.research_centre_name?.trim() || site.facility_name?.trim() || 'Unnamed research centre';
}

/** A compact "City, State, Country" region label, omitting missing parts. */
export function siteRegion(
  site: Pick<ResearchSite, 'city' | 'state' | 'country'>,
): string | null {
  const parts = [site.city, site.state, site.country].map((p) => p?.trim()).filter(Boolean);
  return parts.length ? parts.join(', ') : null;
}

/** A single-line address, falling back to the region when no street address exists. */
export function siteAddress(site: ResearchSite): string {
  return site.address?.trim() || siteRegion(site) || '';
}

export function siteHasCoordinates(site: ResearchSite): boolean {
  return site.has_coordinates && hasUsableCoordinates(site);
}

/** Link to a centre's detail page. */
export function siteHref(siteId: string): string {
  return `/centres/${encodeURIComponent(siteId)}`;
}

/** Ground-level contact rows that actually contain a value. */
export function meaningfulContacts(contacts: ContactInfo[] | undefined): ContactInfo[] {
  return (contacts ?? []).filter((contact) => Boolean(contact.name || contact.phone || contact.email));
}

/*
 * Verification model.
 *
 * These states describe how trustworthy the *record* is. None of them is a
 * participant-availability signal: a verified centre may still be full, and a
 * registry-listed centre is never "confirmed recruiting".
 */
export interface VerificationMeta {
  label: string;
  short: string;
  tone: Tone;
  description: string;
}

export const VERIFICATION_META: Record<SiteVerificationStatus, VerificationMeta> = {
  UNVERIFIED: {
    label: 'Unverified record',
    short: 'Unverified',
    tone: 'neutral',
    description:
      'The centre appears on the trial record but has not been tied back to a registry listing or any authoritative source.',
  },
  REGISTRY_REPORTED: {
    label: 'Registry-reported',
    short: 'Registry',
    tone: 'neutral',
    description:
      'Listed by the source registry feed. This does not confirm the centre is enrolling now or participates beyond the listing.',
  },
  SOURCE_CONFIRMED: {
    label: 'Source-confirmed',
    short: 'Confirmed',
    tone: 'positive',
    description:
      'Re-confirmed against an authoritative source (for example the registry’s own study page) after ingestion.',
  },
  MANUALLY_VERIFIED: {
    label: 'Manually verified',
    short: 'Verified',
    tone: 'positive',
    description:
      'An authorised operator confirmed the centre through a verification workflow, with the method, source and timestamp recorded.',
  },
  STALE: {
    label: 'Verification outdated',
    short: 'Outdated',
    tone: 'caution',
    description: 'The centre’s previous verification is outdated and should be re-checked.',
  },
};

export function verificationMeta(status: string | null | undefined): VerificationMeta {
  if (status && status in VERIFICATION_META) {
    return VERIFICATION_META[status as SiteVerificationStatus];
  }
  return VERIFICATION_META.UNVERIFIED;
}

export const VERIFICATION_FILTER_OPTIONS: { value: SiteVerificationStatus; label: string }[] = [
  { value: 'REGISTRY_REPORTED', label: 'Registry-reported' },
  { value: 'SOURCE_CONFIRMED', label: 'Source-confirmed' },
  { value: 'MANUALLY_VERIFIED', label: 'Manually verified' },
  { value: 'UNVERIFIED', label: 'Unverified' },
  { value: 'STALE', label: 'Verification outdated' },
];

/* ------------------------------------------------------------------ */
/* Map projections                                                     */
/* ------------------------------------------------------------------ */

export interface SiteMarker {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  address: string;
  distanceKm: number | null;
  distanceLabel: string | null;
  verificationStatus: string;
  verificationLabel: string;
  availabilityStatus: string;
  href: string;
}

/** Build the marker data for one site. Returns null when it has no usable coordinates. */
export function siteToMarker(site: ResearchSite): SiteMarker | null {
  if (!siteHasCoordinates(site)) return null;
  return {
    id: site.id,
    name: siteDisplayName(site),
    latitude: site.latitude as number,
    longitude: site.longitude as number,
    address: siteAddress(site),
    distanceKm: site.distance_km,
    distanceLabel: formatDistanceKm(site.distance_km),
    verificationStatus: String(site.verification_status),
    verificationLabel: verificationMeta(String(site.verification_status)).label,
    availabilityStatus: String(site.hospital_availability_status),
    href: siteHref(site.id),
  };
}

/** Markers for a set of sites, dropping those without coordinates. */
export function sitesToMarkers(sites: ResearchSite[]): SiteMarker[] {
  return sites.map(siteToMarker).filter((marker): marker is SiteMarker => marker !== null);
}

export interface MapBounds {
  minLatitude: number;
  maxLatitude: number;
  minLongitude: number;
  maxLongitude: number;
}

/** Bounding box for a set of coordinates, or null when there are none. */
export function boundsFor(points: { latitude: number; longitude: number }[]): MapBounds | null {
  if (points.length === 0) return null;
  let minLatitude = points[0].latitude;
  let maxLatitude = points[0].latitude;
  let minLongitude = points[0].longitude;
  let maxLongitude = points[0].longitude;
  for (const point of points) {
    minLatitude = Math.min(minLatitude, point.latitude);
    maxLatitude = Math.max(maxLatitude, point.latitude);
    minLongitude = Math.min(minLongitude, point.longitude);
    maxLongitude = Math.max(maxLongitude, point.longitude);
  }
  return { minLatitude, maxLatitude, minLongitude, maxLongitude };
}

/**
 * A sensible map centre/zoom fallback when there is no user location and no
 * marker to fit — a neutral world view rather than a guessed place.
 */
export const WORLD_VIEW = { latitude: 20, longitude: 0, zoom: 2 } as const;
