'use client';

import {
  ChevronLeft,
  ChevronRight,
  List,
  Map as MapIcon,
  MapPinOff,
  SlidersHorizontal,
} from 'lucide-react';
import * as React from 'react';

import { EmptyState, QueryErrorState, ResultListSkeleton } from '@/components/common/query-state';
import { CentreCard } from '@/components/sites/centre-card';
import { LocationSelector } from '@/components/sites/location-selector';
import { ResearchMap } from '@/components/sites/research-map';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  DEFAULT_RADIUS_KM,
  VERIFICATION_FILTER_OPTIONS,
  sitesToMarkers,
} from '@/lib/geo';
import { usePreferredLocation } from '@/lib/hooks/use-preferred-location';
import { useNearbySites, useSites } from '@/lib/hooks/use-sites';
import { RECRUITMENT_STATUS_OPTIONS, STUDY_PHASE_OPTIONS } from '@/lib/trials';
import { cn } from '@/lib/utils';

const ALL = '__all__';
const PAGE_SIZE = 20;

type ViewMode = 'map' | 'list';

interface SiteFilterState {
  city: string;
  state: string;
  country: string;
  status: string;
  phase: string;
  verification: string;
}

const EMPTY_FILTERS: SiteFilterState = {
  city: '',
  state: '',
  country: '',
  status: ALL,
  phase: ALL,
  verification: ALL,
};

export function CentresDiscoveryView() {
  const { location, setLocation, clearLocation, hasCoordinates } = usePreferredLocation();
  const [radiusKm, setRadiusKm] = React.useState<number>(DEFAULT_RADIUS_KM);
  const [filters, setFilters] = React.useState<SiteFilterState>(EMPTY_FILTERS);
  const [viewMode, setViewMode] = React.useState<ViewMode>('map');
  const [selectedSiteId, setSelectedSiteId] = React.useState<string | null>(null);
  const [page, setPage] = React.useState(1);

  const cityParam = filters.city.trim() || undefined;
  const stateParam = filters.state.trim() || undefined;
  const countryParam = filters.country.trim() || undefined;
  const statusParam = filters.status === ALL ? undefined : filters.status;
  const phaseParam = filters.phase === ALL ? undefined : filters.phase;
  const verificationParam = filters.verification === ALL ? undefined : filters.verification;

  const listQuery = useSites({
    city: cityParam,
    state: stateParam,
    country: countryParam,
    status: statusParam,
    phase: phaseParam,
    verification_status: verificationParam,
    page,
    page_size: PAGE_SIZE,
  });

  const nearbyParams = React.useMemo(() => {
    if (!hasCoordinates || !location?.latitude || !location?.longitude) return null;
    return {
      latitude: location.latitude,
      longitude: location.longitude,
      radius_km: radiusKm,
      limit: 50,
      city: cityParam,
      state: stateParam,
      country: countryParam,
      status: statusParam,
      phase: phaseParam,
      verification_status: verificationParam,
    };
  }, [
    hasCoordinates,
    location?.latitude,
    location?.longitude,
    radiusKm,
    cityParam,
    stateParam,
    countryParam,
    statusParam,
    phaseParam,
    verificationParam,
  ]);

  const nearbyQuery = useNearbySites(nearbyParams);

  const usingNearby = Boolean(nearbyParams);
  const activeQuery = usingNearby ? nearbyQuery : listQuery;
  const sites = React.useMemo(
    () => (usingNearby ? nearbyQuery.data?.items ?? [] : listQuery.data?.items ?? []),
    [usingNearby, nearbyQuery.data, listQuery.data],
  );
  const total = usingNearby ? nearbyQuery.data?.meta.total ?? 0 : listQuery.data?.total ?? 0;
  const totalPages = usingNearby ? 1 : listQuery.data?.total_pages ?? 1;

  const markers = React.useMemo(() => sitesToMarkers(sites), [sites]);
  const unmappedCount = sites.length - markers.length;

  function resetFilters() {
    setFilters(EMPTY_FILTERS);
    setPage(1);
    setSelectedSiteId(null);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="p-6">
          <LocationSelector
            compact
            location={location}
            radiusKm={radiusKm}
            onLocationChange={(next) => {
              setLocation(next);
              setPage(1);
            }}
            onLocationClear={() => {
              clearLocation();
              setPage(1);
            }}
            onRadiusChange={(km) => {
              setRadiusKm(km);
              setPage(1);
            }}
            onApplyText={(fields) => {
              setFilters((prev) => ({
                ...prev,
                city: fields.city ?? '',
                country: fields.country ?? '',
              }));
              setPage(1);
            }}
          />
        </CardContent>
      </Card>

      <div className="grid gap-8 lg:grid-cols-[260px_1fr]">
        <aside aria-label="Centre filters" className="space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="inline-flex items-center gap-2 text-sm font-semibold text-foreground">
              <SlidersHorizontal className="size-4" aria-hidden="true" />
              Filters
            </h2>
            <Button variant="ghost" size="sm" onClick={resetFilters}>
              Reset
            </Button>
          </div>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="centre-city">City</Label>
              <Input
                id="centre-city"
                value={filters.city}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, city: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. Boston"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="centre-state">State / province</Label>
              <Input
                id="centre-state"
                value={filters.state}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, state: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. Massachusetts"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="centre-country">Country</Label>
              <Input
                id="centre-country"
                value={filters.country}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, country: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. India"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="centre-status">Trial recruitment status</Label>
              <Select
                value={filters.status}
                onValueChange={(value) => {
                  setFilters((prev) => ({ ...prev, status: value }));
                  setPage(1);
                }}
              >
                <SelectTrigger id="centre-status">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL}>Any status</SelectItem>
                  {RECRUITMENT_STATUS_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="centre-phase">Study phase</Label>
              <Select
                value={filters.phase}
                onValueChange={(value) => {
                  setFilters((prev) => ({ ...prev, phase: value }));
                  setPage(1);
                }}
              >
                <SelectTrigger id="centre-phase">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL}>Any phase</SelectItem>
                  {STUDY_PHASE_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="centre-verification">Record verification</Label>
              <Select
                value={filters.verification}
                onValueChange={(value) => {
                  setFilters((prev) => ({ ...prev, verification: value }));
                  setPage(1);
                }}
              >
                <SelectTrigger id="centre-verification">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL}>Any verification</SelectItem>
                  {VERIFICATION_FILTER_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <p className="text-xs leading-relaxed text-muted-foreground">
            Trial recruitment status applies to the study record only and never proves a specific
            hospital has an open slot.
          </p>
        </aside>

        <div className="min-w-0 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <p className="text-sm text-muted-foreground" aria-live="polite">
                {activeQuery.isPending
                  ? 'Loading research centres…'
                  : `${total} ${total === 1 ? 'centre' : 'centres'} found${
                      usingNearby ? ` within ${radiusKm} km` : ''
                    }`}
              </p>
              {unmappedCount > 0 ? (
                <p className="text-xs text-muted-foreground">
                  {unmappedCount} {unmappedCount === 1 ? 'centre has' : 'centres have'} no verified
                  coordinates yet and appear in the list only.
                </p>
              ) : null}
            </div>

            <div className="inline-flex rounded-md border border-border bg-secondary/60 p-0.5">
              <button
                type="button"
                aria-pressed={viewMode === 'map'}
                onClick={() => setViewMode('map')}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[calc(var(--radius)-4px)] px-3 py-1.5 text-sm font-medium transition-colors',
                  viewMode === 'map'
                    ? 'bg-card text-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <MapIcon className="size-4" aria-hidden="true" />
                Map
              </button>
              <button
                type="button"
                aria-pressed={viewMode === 'list'}
                onClick={() => setViewMode('list')}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[calc(var(--radius)-4px)] px-3 py-1.5 text-sm font-medium transition-colors',
                  viewMode === 'list'
                    ? 'bg-card text-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <List className="size-4" aria-hidden="true" />
                List
              </button>
            </div>
          </div>

          {activeQuery.isPending ? (
            <ResultListSkeleton />
          ) : activeQuery.isError ? (
            <QueryErrorState error={activeQuery.error} onRetry={() => activeQuery.refetch()} />
          ) : sites.length === 0 ? (
            <EmptyState
              icon={MapPinOff}
              title="No research centres found"
              description={
                usingNearby
                  ? 'No centres with known coordinates were found within your selected radius. Try expanding the radius or clearing location filters.'
                  : 'Adjust your city, country or trial filters to see matching research centres.'
              }
              action={
                <Button variant="outline" onClick={resetFilters}>
                  Reset filters
                </Button>
              }
            />
          ) : (
            <div className="space-y-5">
              {viewMode === 'map' ? (
                <ResearchMap
                  markers={markers}
                  selectedId={selectedSiteId}
                  onSelectMarker={(marker) => setSelectedSiteId(marker.id)}
                  userLocation={
                    hasCoordinates && location?.latitude && location?.longitude
                      ? { latitude: location.latitude, longitude: location.longitude }
                      : null
                  }
                  radiusKm={hasCoordinates ? radiusKm : undefined}
                  className="h-[420px] w-full"
                />
              ) : null}

              <ul className="grid gap-4 md:grid-cols-2">
                {sites.map((site) => (
                  <li key={site.id}>
                    <CentreCard
                      site={site}
                      selected={selectedSiteId === site.id}
                      onSelect={(target) => {
                        setSelectedSiteId(target.id);
                        setViewMode('map');
                      }}
                    />
                  </li>
                ))}
              </ul>
            </div>
          )}

          {!usingNearby && totalPages > 1 ? (
            <nav
              aria-label="Research centre pages"
              className="flex items-center justify-between gap-4 border-t border-border pt-4"
            >
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((value) => Math.max(1, value - 1))}
              >
                <ChevronLeft aria-hidden="true" />
                Previous
              </Button>
              <span className="text-sm text-muted-foreground">
                Page {page} of {totalPages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((value) => value + 1)}
              >
                Next
                <ChevronRight aria-hidden="true" />
              </Button>
            </nav>
          ) : null}
        </div>
      </div>
    </div>
  );
}
