'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import {
  ChevronLeft,
  ChevronRight,
  History,
  Search,
  SearchX,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import { useRouter, useSearchParams } from 'next/navigation';
import * as React from 'react';

import { EmptyState, QueryErrorState, ResultListSkeleton } from '@/components/common/query-state';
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
import { Separator } from '@/components/ui/separator';
import { TrialCard } from '@/components/trials/trial-card';
import { hybridSearch, listTrials } from '@/lib/api/endpoints';
import { queryKeys } from '@/lib/api/query-keys';
import { DEFAULT_RADIUS_KM, RADIUS_OPTIONS } from '@/lib/geo';
import {
  formatPreferredLocation,
  usePreferredLocation,
} from '@/lib/hooks/use-preferred-location';
import { useRecentSearches } from '@/lib/hooks/use-recent-searches';
import type { TrialCardData } from '@/lib/trial-mappers';
import { searchResultToCard, trialSummaryToCard } from '@/lib/trial-mappers';
import {
  RECRUITMENT_STATUS_OPTIONS,
  SORT_OPTIONS,
  STUDY_PHASE_OPTIONS,
} from '@/lib/trials';
import { cn } from '@/lib/utils';

const PAGE_SIZE = 10;
const ALL = '__all__';

type Mode = 'keyword' | 'smart';

interface Filters {
  status: string;
  phase: string;
  country: string;
  state: string;
  city: string;
  condition: string;
  radiusKm: string;
}

const EMPTY_FILTERS: Filters = {
  status: ALL,
  phase: ALL,
  country: '',
  state: '',
  city: '',
  condition: '',
  radiusKm: String(DEFAULT_RADIUS_KM),
};

function sortCards(cards: TrialCardData[], sort: string): TrialCardData[] {
  if (sort !== 'recently_updated') return cards;
  return [...cards].sort((a, b) => {
    const aDate = a.registryLastUpdatedRaw ?? '';
    const bDate = b.registryLastUpdatedRaw ?? '';
    return bDate.localeCompare(aDate);
  });
}

function activeFilterSummary(filters: Filters): string[] {
  const active: string[] = [];
  if (filters.status !== ALL) {
    active.push(
      RECRUITMENT_STATUS_OPTIONS.find((option) => option.value === filters.status)?.label ??
        filters.status,
    );
  }
  if (filters.phase !== ALL) {
    active.push(
      STUDY_PHASE_OPTIONS.find((option) => option.value === filters.phase)?.label ?? filters.phase,
    );
  }
  if (filters.country.trim()) active.push(`Country: ${filters.country.trim()}`);
  if (filters.state.trim()) active.push(`State: ${filters.state.trim()}`);
  if (filters.city.trim()) active.push(`City: ${filters.city.trim()}`);
  if (filters.condition.trim()) active.push(`Condition: ${filters.condition.trim()}`);
  return active;
}

export function DiscoveryView() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get('q') ?? '';

  const [queryInput, setQueryInput] = React.useState(initialQuery);
  const [submittedQuery, setSubmittedQuery] = React.useState(initialQuery);
  const [mode, setMode] = React.useState<Mode>(initialQuery ? 'smart' : 'keyword');
  const [filters, setFilters] = React.useState<Filters>(EMPTY_FILTERS);
  const [sort, setSort] = React.useState<string>('best_match');
  const [page, setPage] = React.useState(1);

  const { recentSearches, recordSearch } = useRecentSearches();
  const { location: preferredLocation, hasCoordinates } = usePreferredLocation();
  const preferredLocationLabel = formatPreferredLocation(preferredLocation);

  const hasQuery = submittedQuery.trim().length > 0;

  const statusParam = filters.status === ALL ? undefined : filters.status;
  const phaseParam = filters.phase === ALL ? undefined : filters.phase;
  const countryParam = filters.country.trim() || undefined;
  const stateParam = filters.state.trim() || undefined;
  const cityParam = filters.city.trim() || undefined;
  const conditionParam = filters.condition.trim() || undefined;
  const latParam = hasCoordinates ? preferredLocation?.latitude : undefined;
  const lonParam = hasCoordinates ? preferredLocation?.longitude : undefined;
  const radiusParam = hasCoordinates ? Number(filters.radiusKm) || DEFAULT_RADIUS_KM : undefined;

  const keywordQuery = useQuery({
    queryKey: queryKeys.trials.list({
      q: submittedQuery || undefined,
      status: statusParam,
      phase: phaseParam,
      country: countryParam,
      condition: conditionParam,
      page,
      page_size: PAGE_SIZE,
    }),
    queryFn: ({ signal }) =>
      listTrials(
        {
          q: submittedQuery || undefined,
          status: statusParam,
          phase: phaseParam,
          country: countryParam,
          condition: conditionParam,
          page,
          page_size: PAGE_SIZE,
        },
        signal,
      ),
    enabled: mode === 'keyword',
    placeholderData: keepPreviousData,
  });

  const smartQuery = useQuery({
    queryKey: queryKeys.search.hybrid({
      q: submittedQuery,
      limit: PAGE_SIZE,
      status: statusParam,
      phase: phaseParam,
      country: countryParam,
      state: stateParam,
      city: cityParam,
      condition: conditionParam,
      latitude: latParam,
      longitude: lonParam,
      radius_km: radiusParam,
    }),
    queryFn: ({ signal }) =>
      hybridSearch(
        {
          q: submittedQuery,
          limit: PAGE_SIZE,
          status: statusParam,
          phase: phaseParam,
          country: countryParam,
          state: stateParam,
          city: cityParam,
          condition: conditionParam,
          latitude: latParam,
          longitude: lonParam,
          radius_km: radiusParam,
        },
        signal,
      ),
    enabled: mode === 'smart' && hasQuery,
    placeholderData: keepPreviousData,
  });

  const activeQuery = mode === 'keyword' ? keywordQuery : smartQuery;

  const cards: TrialCardData[] = React.useMemo(() => {
    if (mode === 'keyword') {
      const items = keywordQuery.data?.items ?? [];
      return sortCards(items.map(trialSummaryToCard), sort);
    }
    const results = smartQuery.data?.results ?? [];
    return sortCards(results.map(searchResultToCard), sort);
  }, [mode, keywordQuery.data, smartQuery.data, sort]);

  const total = mode === 'keyword' ? keywordQuery.data?.total ?? 0 : smartQuery.data?.total ?? 0;
  const totalPages = mode === 'keyword' ? keywordQuery.data?.total_pages ?? 1 : 1;
  const isPartial = mode === 'smart' ? Boolean(smartQuery.data?.partial) : false;

  function runSearch(nextQuery: string) {
    const trimmed = nextQuery.trim();
    setSubmittedQuery(trimmed);
    setPage(1);
    if (trimmed) recordSearch(trimmed);
    const params = new URLSearchParams();
    if (trimmed) params.set('q', trimmed);
    router.replace(params.toString() ? `/trials?${params.toString()}` : '/trials', {
      scroll: false,
    });
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runSearch(queryInput);
  }

  function resetFilters() {
    setFilters(EMPTY_FILTERS);
    setPage(1);
  }

  const filterChips = activeFilterSummary(filters);

  return (
    <div className="space-y-8">
      {/* Search controls */}
      <Card>
        <CardContent className="space-y-4 p-6">
          <form onSubmit={submit} role="search" className="flex flex-col gap-3 lg:flex-row">
            <div className="flex-1">
              <Label htmlFor="discovery-search" className="sr-only">
                Search clinical trials
              </Label>
              <Input
                id="discovery-search"
                type="search"
                autoComplete="off"
                placeholder="Describe a condition, treatment or location"
                value={queryInput}
                onChange={(event) => setQueryInput(event.target.value)}
                className="h-11"
              />
            </div>
            <div className="flex gap-2">
              <Button type="submit" className="h-11">
                <Search aria-hidden="true" />
                Search
              </Button>
            </div>
          </form>

          <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
            <fieldset className="flex items-center gap-2">
              <legend className="sr-only">Search mode</legend>
              <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Mode
              </span>
              <div className="inline-flex rounded-md border border-border bg-secondary/60 p-0.5">
                {(
                  [
                    { value: 'keyword', label: 'Keyword' },
                    { value: 'smart', label: 'Smart (semantic + keyword)' },
                  ] as const
                ).map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => {
                      setMode(option.value);
                      setPage(1);
                    }}
                    aria-pressed={mode === option.value}
                    className={cn(
                      'rounded-[calc(var(--radius)-4px)] px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                      mode === option.value
                        ? 'bg-card text-foreground shadow-sm'
                        : 'text-muted-foreground hover:text-foreground',
                    )}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </fieldset>

            <div className="flex items-center gap-2">
              <Label htmlFor="sort" className="text-xs uppercase tracking-wide text-muted-foreground">
                Sort
              </Label>
              <Select value={sort} onValueChange={setSort}>
                <SelectTrigger id="sort" className="h-9 w-[190px]">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {SORT_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          {mode === 'smart' ? (
            <p className="flex items-center gap-2 text-xs text-muted-foreground">
              <Sparkles className="size-3.5 text-accent" aria-hidden="true" />
              Smart search fuses keyword and semantic retrieval. Results are ordered by retrieval
              relevance, so “Recently updated” re-sorts the results currently shown.
            </p>
          ) : null}

          {recentSearches.length > 0 ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <History className="size-3.5" aria-hidden="true" />
                Recent:
              </span>
              {recentSearches.slice(0, 5).map((entry) => (
                <button
                  key={entry.query}
                  type="button"
                  onClick={() => {
                    setQueryInput(entry.query);
                    runSearch(entry.query);
                  }}
                  className="rounded-full border border-border bg-card px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                >
                  {entry.query}
                </button>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid gap-8 lg:grid-cols-[280px_1fr]">
        {/* Filters */}
        <aside aria-label="Search filters" className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="inline-flex items-center gap-2 text-sm font-semibold text-foreground">
              <SlidersHorizontal className="size-4" aria-hidden="true" />
              Filters
            </h2>
            {filterChips.length > 0 ? (
              <Button variant="ghost" size="sm" onClick={resetFilters}>
                Reset
              </Button>
            ) : null}
          </div>

          <div className="space-y-5">
            <div className="space-y-1.5">
              <Label htmlFor="filter-status">Recruitment status</Label>
              <Select
                value={filters.status}
                onValueChange={(value) => {
                  setFilters((prev) => ({ ...prev, status: value }));
                  setPage(1);
                }}
              >
                <SelectTrigger id="filter-status">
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
              <Label htmlFor="filter-phase">Study phase</Label>
              <Select
                value={filters.phase}
                onValueChange={(value) => {
                  setFilters((prev) => ({ ...prev, phase: value }));
                  setPage(1);
                }}
              >
                <SelectTrigger id="filter-phase">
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
              <Label htmlFor="filter-country">Country</Label>
              <Input
                id="filter-country"
                value={filters.country}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, country: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. India"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="filter-state">State / province</Label>
              <Input
                id="filter-state"
                value={filters.state}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, state: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. Maharashtra"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="filter-city">City</Label>
              <Input
                id="filter-city"
                value={filters.city}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, city: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. Mumbai"
              />
            </div>

            {hasCoordinates ? (
              <div className="space-y-1.5">
                <Label htmlFor="filter-radius">Radius from {preferredLocationLabel ?? 'location'}</Label>
                <Select
                  value={filters.radiusKm}
                  onValueChange={(value) => {
                    setFilters((prev) => ({ ...prev, radiusKm: value }));
                    setPage(1);
                  }}
                >
                  <SelectTrigger id="filter-radius">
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
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="filter-condition">Condition</Label>
              <Input
                id="filter-condition"
                value={filters.condition}
                onChange={(event) => {
                  setFilters((prev) => ({ ...prev, condition: event.target.value }));
                  setPage(1);
                }}
                placeholder="e.g. Type 2 Diabetes"
              />
            </div>
          </div>

          <Separator />

          <p className="text-xs leading-relaxed text-muted-foreground">
            Filters apply to registry records only. A recruitment status never confirms that a
            specific hospital currently has an available place.
          </p>
        </aside>

        {/* Results */}
        <div className="min-w-0 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {activeQuery.isFetching && !cards.length
                ? 'Searching…'
                : total > 0
                  ? `${total} ${total === 1 ? 'study' : 'studies'} found`
                  : 'No studies found'}
            </p>
            {filterChips.length > 0 ? (
              <ul className="flex flex-wrap gap-1.5" aria-label="Active filters">
                {filterChips.map((chip) => (
                  <li
                    key={chip}
                    className="rounded-full bg-primary-muted px-2.5 py-0.5 text-xs font-medium text-primary"
                  >
                    {chip}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>

          {isPartial ? (
            <p className="rounded-md border border-unknown/30 bg-unknown-soft px-3 py-2 text-xs text-unknown-foreground">
              One retrieval component was unavailable, so these results may be incomplete.
            </p>
          ) : null}

          {activeQuery.isPending ? (
            <ResultListSkeleton />
          ) : activeQuery.isError ? (
            <QueryErrorState error={activeQuery.error} onRetry={() => activeQuery.refetch()} />
          ) : cards.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title={hasQuery ? 'No studies matched your search' : 'No studies available yet'}
              description={
                hasQuery
                  ? 'Try broader wording, remove a filter, or switch search mode.'
                  : 'Try a search such as “clinical trials for Type 2 diabetes”, or adjust the filters.'
              }
              action={
                filterChips.length > 0 ? (
                  <Button variant="outline" onClick={resetFilters}>
                    Reset filters
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <ul className="space-y-4">
              {cards.map((card) => (
                <li key={`${card.registrySource}:${card.registryId}`}>
                  <TrialCard trial={card} />
                </li>
              ))}
            </ul>
          )}

          {mode === 'keyword' && totalPages > 1 ? (
            <nav
              aria-label="Search results pages"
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
