'use client';

import { MapPin } from 'lucide-react';
import dynamic from 'next/dynamic';
import * as React from 'react';

import { Skeleton } from '@/components/ui/skeleton';
import type { SiteMarker } from '@/lib/geo';
import { cn } from '@/lib/utils';

const ResearchMapCanvas = dynamic(() => import('@/components/sites/research-map-canvas'), {
  ssr: false,
  loading: () => <Skeleton className="h-full w-full rounded-lg" />,
});

export interface ResearchMapProps {
  markers: SiteMarker[];
  selectedId?: string | null;
  onSelectMarker?: (marker: SiteMarker) => void;
  userLocation?: { latitude: number; longitude: number } | null;
  radiusKm?: number;
  className?: string;
  emptyMessage?: string;
}

/**
 * Interactive research-centre map (Leaflet + OpenStreetMap-compatible tiles).
 *
 * Uses dynamic client-only loading so Next.js SSR never touches `window`.
 * When no marker carries usable coordinates, renders an honest fallback rather
 * than plotting guessed positions.
 */
export function ResearchMap({
  markers,
  selectedId,
  onSelectMarker,
  userLocation,
  radiusKm,
  className,
  emptyMessage = 'No mappable coordinates are available for the current results.',
}: ResearchMapProps) {
  const hasAnyPoint =
    markers.length > 0 ||
    Boolean(userLocation && Number.isFinite(userLocation.latitude) && Number.isFinite(userLocation.longitude));

  return (
    <div className={cn('relative overflow-hidden rounded-lg border border-border bg-muted/40', className)}>
      {hasAnyPoint ? (
        <ResearchMapCanvas
          markers={markers}
          selectedId={selectedId}
          onSelectMarker={onSelectMarker}
          userLocation={userLocation}
          radiusKm={radiusKm}
          className="h-full min-h-[340px] w-full"
        />
      ) : (
        <div className="flex h-full min-h-[260px] flex-col items-center justify-center gap-2 p-6 text-center">
          <MapPin className="size-8 text-muted-foreground" aria-hidden="true" />
          <p className="max-w-md text-sm text-muted-foreground">{emptyMessage}</p>
        </div>
      )}
    </div>
  );
}
