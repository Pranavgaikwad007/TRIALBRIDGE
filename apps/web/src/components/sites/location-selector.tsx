'use client';

import { Crosshair, Loader2, MapPin, X } from 'lucide-react';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { RADIUS_OPTIONS } from '@/lib/geo';
import {
  type PreferredLocation,
  cityLocation,
  deviceLocationFromCoords,
  formatPreferredLocation,
} from '@/lib/hooks/use-preferred-location';

export interface LocationSelectorProps {
  location: PreferredLocation | null;
  radiusKm: number;
  onLocationChange: (next: PreferredLocation) => void;
  onLocationClear: () => void;
  onRadiusChange: (radiusKm: number) => void;
  /** Optional callback when text-only fields are applied directly to filters. */
  onApplyText?: (fields: { city?: string; state?: string; country?: string; postalCode?: string }) => void;
  compact?: boolean;
}

/**
 * Opt-in patient location selector.
 *
 * - Never requests browser geolocation automatically.
 * - Stores device coordinates only after an explicit click and always coarsened
 *   to ~1.1 km precision inside `deviceLocationFromCoords`.
 * - Users can search by city/postal code or browse with no location at all.
 */
export function LocationSelector({
  location,
  radiusKm,
  onLocationChange,
  onLocationClear,
  onRadiusChange,
  onApplyText,
  compact = false,
}: LocationSelectorProps) {
  const [city, setCity] = React.useState(location?.city ?? '');
  const [country, setCountry] = React.useState(location?.country ?? '');
  const [postalCode, setPostalCode] = React.useState(location?.postalCode ?? '');
  const [geoPending, setGeoPending] = React.useState(false);
  const [geoError, setGeoError] = React.useState<string | null>(null);

  const label = formatPreferredLocation(location);

  function handleApplyCity(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setGeoError(null);
    const trimmedCity = city.trim();
    const trimmedCountry = country.trim();
    const trimmedPostal = postalCode.trim();
    if (!trimmedCity && !trimmedCountry && !trimmedPostal) {
      onLocationClear();
      onApplyText?.({});
      return;
    }
    const next = cityLocation({
      city: trimmedCity || undefined,
      country: trimmedCountry || undefined,
      postalCode: trimmedPostal || undefined,
    });
    onLocationChange(next);
    onApplyText?.({
      city: next.city,
      country: next.country,
      postalCode: next.postalCode,
    });
  }

  function handleUseDeviceLocation() {
    setGeoError(null);
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGeoError('Your browser does not support device location. You can enter a city instead.');
      return;
    }
    setGeoPending(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setGeoPending(false);
        const { latitude, longitude } = position.coords;
        onLocationChange(deviceLocationFromCoords(latitude, longitude));
      },
      (error) => {
        setGeoPending(false);
        if (error.code === error.PERMISSION_DENIED) {
          setGeoError(
            'Location permission was declined. You can continue searching by city or without a location.',
          );
        } else {
          setGeoError('Could not determine your location right now. Try entering a city instead.');
        }
      },
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 300_000 },
    );
  }

  function handleClear() {
    setCity('');
    setCountry('');
    setPostalCode('');
    setGeoError(null);
    onLocationClear();
    onApplyText?.({});
  }

  return (
    <div className="space-y-4">
      {label ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-primary/25 bg-primary-muted/60 px-3 py-2 text-sm">
          <span className="inline-flex items-center gap-2 text-foreground">
            <MapPin className="size-4 text-primary" aria-hidden="true" />
            <span>
              Using: <strong>{label}</strong>
              {location?.source === 'device' ? (
                <span className="ml-1 text-xs text-muted-foreground">(approx. ~1 km, local only)</span>
              ) : null}
            </span>
          </span>
          <Button type="button" variant="ghost" size="sm" onClick={handleClear}>
            <X className="size-3.5" aria-hidden="true" />
            Clear
          </Button>
        </div>
      ) : null}

      <form
        onSubmit={handleApplyCity}
        className={compact ? 'grid gap-3 sm:grid-cols-2 lg:grid-cols-4' : 'grid gap-3 sm:grid-cols-2'}
      >
        <div className="space-y-1.5">
          <Label htmlFor="loc-city">City</Label>
          <Input
            id="loc-city"
            value={city}
            onChange={(event) => setCity(event.target.value)}
            placeholder="e.g. Mumbai"
            autoComplete="address-level2"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="loc-postal">Postal code (optional)</Label>
          <Input
            id="loc-postal"
            value={postalCode}
            onChange={(event) => setPostalCode(event.target.value)}
            placeholder="e.g. 400012"
            autoComplete="postal-code"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="loc-country">Country</Label>
          <Input
            id="loc-country"
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            placeholder="e.g. India"
            autoComplete="country-name"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="loc-radius">Search radius</Label>
          <Select
            value={String(radiusKm)}
            onValueChange={(value) => onRadiusChange(Number(value))}
          >
            <SelectTrigger id="loc-radius">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {RADIUS_OPTIONS.map((km) => (
                <SelectItem key={km} value={String(km)}>
                  Within {km} km
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className={compact ? 'flex flex-wrap gap-2 sm:col-span-2 lg:col-span-4' : 'flex flex-wrap gap-2 sm:col-span-2'}>
          <Button type="submit" size="sm">
            Apply location
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={geoPending}
            onClick={handleUseDeviceLocation}
          >
            {geoPending ? (
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            ) : (
              <Crosshair className="size-4" aria-hidden="true" />
            )}
            Use my device location
          </Button>
        </div>
      </form>

      {geoError ? (
        <p role="alert" className="text-xs text-destructive">
          {geoError}
        </p>
      ) : null}

      <p className="text-xs leading-relaxed text-muted-foreground">
        Location is optional — you can search TrialBridge without sharing your address. If you
        choose device location, coordinates are rounded to ~1 km and kept only in your browser to
        centre distance queries. Proximity never indicates clinical eligibility.
      </p>
    </div>
  );
}
