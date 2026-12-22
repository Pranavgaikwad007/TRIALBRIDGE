import { describe, expect, it } from 'vitest';

import {
  cityLocation,
  deviceLocationFromCoords,
  formatPreferredLocation,
  hasLocationCoordinates,
  isValidPreferredLocation,
} from '@/lib/hooks/use-preferred-location';

describe('preferred location privacy helpers', () => {
  it('coarsens device coordinates before persistence', () => {
    const loc = deviceLocationFromCoords(19.07609, 72.87774);
    expect(loc.source).toBe('device');
    expect(loc.latitude).toBe(19.08);
    expect(loc.longitude).toBe(72.88);
    expect(hasLocationCoordinates(loc)).toBe(true);
  });

  it('keeps city/postal preferences text-only with no coordinates', () => {
    const loc = cityLocation({ city: ' Mumbai ', country: ' India ', postalCode: ' 400012 ' });
    expect(loc.source).toBe('city');
    expect(loc.latitude).toBeUndefined();
    expect(loc.longitude).toBeUndefined();
    expect(loc.label).toBe('Mumbai, India');
    expect(hasLocationCoordinates(loc)).toBe(false);
    expect(formatPreferredLocation(loc)).toBe('Mumbai, India');
  });

  it('rejects malformed stored location values', () => {
    expect(isValidPreferredLocation(null)).toBe(false);
    expect(isValidPreferredLocation({ label: 'Boston', source: 'ip' })).toBe(false);
    expect(isValidPreferredLocation({ label: 'Boston', source: 'city' })).toBe(true);
  });
});
