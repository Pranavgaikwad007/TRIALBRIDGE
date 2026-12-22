import { describe, expect, it } from 'vitest';

import {
  DEFAULT_RADIUS_KM,
  MAX_RADIUS_KM,
  boundsFor,
  clampRadiusKm,
  coarsenCoordinate,
  formatDistanceKm,
  haversineKm,
  isValidCoordinates,
  siteAddress,
  siteDisplayName,
  siteToMarker,
  sitesToMarkers,
  verificationMeta,
} from '@/lib/geo';
import type { ResearchSite } from '@/types/api';

function makeSite(overrides: Partial<ResearchSite> = {}): ResearchSite {
  return {
    id: 'site-1',
    trial_id: 'trial-1',
    site_key: 'city-hospital-boston-ma-us',
    research_centre_name: 'City Hospital Research Centre',
    facility_name: 'City Hospital',
    address_lines: ['100 Main St'],
    address: '100 Main St, Boston, MA',
    city: 'Boston',
    state: 'MA',
    country: 'United States',
    postal_code: '02114',
    latitude: 42.3601,
    longitude: -71.0589,
    has_coordinates: true,
    distance_km: 3.4,
    registry_site_status: 'RECRUITING',
    hospital_availability_status: 'UNVERIFIED',
    availability_verified_at: null,
    verification_status: 'REGISTRY_REPORTED',
    verification_method: null,
    verification_source: null,
    verified_at: null,
    registry_source: 'clinicaltrials_gov',
    source_url: 'https://clinicaltrials.gov/study/NCT00000001',
    registry_last_updated_date: '2026-12-01',
    last_verified_at: null,
    geocode_status: 'OK',
    contacts: [],
    availability_notice: 'Availability is unverified.',
    ...overrides,
  };
}

describe('geo helpers', () => {
  it('validates coordinate ranges strictly', () => {
    expect(isValidCoordinates(0, 0)).toBe(true);
    expect(isValidCoordinates(90, -180)).toBe(true);
    expect(isValidCoordinates(-90, 180)).toBe(true);
    expect(isValidCoordinates(91, 0)).toBe(false);
    expect(isValidCoordinates(0, 181)).toBe(false);
    expect(isValidCoordinates(NaN, 0)).toBe(false);
    expect(isValidCoordinates(null, 10)).toBe(false);
  });

  it('computes Haversine distance accurately in km', () => {
    // Same point
    expect(haversineKm(19.076, 72.8777, 19.076, 72.8777)).toBeCloseTo(0, 6);
    // Mumbai to Pune (~118-120 km great-circle)
    const km = haversineKm(19.076, 72.8777, 18.5204, 73.8567);
    expect(km).toBeGreaterThan(115);
    expect(km).toBeLessThan(125);
  });

  it('clamps radii to server-compatible bounds', () => {
    expect(clampRadiusKm(undefined)).toBe(DEFAULT_RADIUS_KM);
    expect(clampRadiusKm(-10)).toBe(DEFAULT_RADIUS_KM);
    expect(clampRadiusKm(25)).toBe(25);
    expect(clampRadiusKm(9999)).toBe(MAX_RADIUS_KM);
  });

  it('coarsens coordinates to ~1.1 km precision for privacy', () => {
    expect(coarsenCoordinate(19.07609)).toBe(19.08);
    expect(coarsenCoordinate(-71.05891)).toBe(-71.06);
  });

  it('formats distances cleanly in metres and kilometres', () => {
    expect(formatDistanceKm(null)).toBeNull();
    expect(formatDistanceKm(-1)).toBeNull();
    expect(formatDistanceKm(0.45)).toBe('450 m');
    expect(formatDistanceKm(3.42)).toBe('3.4 km');
    expect(formatDistanceKm(120.7)).toBe('121 km');
  });

  it('projects only sites with usable coordinates into map markers', () => {
    const valid = makeSite();
    const missing = makeSite({ id: 'site-2', latitude: null, longitude: null, has_coordinates: false });
    const badFlag = makeSite({ id: 'site-3', latitude: 999, longitude: 0, has_coordinates: true });

    expect(siteToMarker(missing)).toBeNull();
    expect(siteToMarker(badFlag)).toBeNull();

    const markers = sitesToMarkers([valid, missing, badFlag]);
    expect(markers).toHaveLength(1);
    expect(markers[0].id).toBe('site-1');
    expect(markers[0].distanceLabel).toBe('3.4 km');
    expect(markers[0].href).toBe('/centres/site-1');
  });

  it('handles display name and address fallbacks', () => {
    const site = makeSite({ research_centre_name: null, facility_name: 'General Hospital', address: '' });
    expect(siteDisplayName(site)).toBe('General Hospital');
    expect(siteAddress(site)).toBe('Boston, MA, United States');
  });

  it('computes bounding boxes and returns null when empty', () => {
    expect(boundsFor([])).toBeNull();
    expect(
      boundsFor([
        { latitude: 10, longitude: 20 },
        { latitude: 30, longitude: -5 },
      ]),
    ).toEqual({ minLatitude: 10, maxLatitude: 30, minLongitude: -5, maxLongitude: 20 });
  });

  it('maps unknown verification statuses to UNVERIFIED', () => {
    expect(verificationMeta('UNKNOWN_VALUE').label).toBe('Unverified record');
    expect(verificationMeta('MANUALLY_VERIFIED').label).toBe('Manually verified');
    expect(verificationMeta('STALE').label).toBe('Verification outdated');
  });
});
