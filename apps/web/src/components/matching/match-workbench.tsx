'use client';

import { useMutation } from '@tanstack/react-query';
import {
  AlertCircle,
  ArrowRight,
  Loader2,
  Search,
  SearchX,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { HospitalAvailabilityNotice, SafetyDisclaimer } from '@/components/common/notices';
import { EmptyState, QueryErrorState } from '@/components/common/query-state';
import { TrialMatchCard } from '@/components/matching/trial-match-card';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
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
import { Skeleton } from '@/components/ui/skeleton';
import { ApiError } from '@/lib/api/client';
import { matchPatient } from '@/lib/api/endpoints';
import { usePatientMatchHistory } from '@/lib/hooks/use-patient';
import { usePatientSession } from '@/lib/hooks/use-session';
import { RECRUITMENT_STATUS_OPTIONS, STUDY_PHASE_OPTIONS, registryLabel } from '@/lib/trials';
import { formatDateTime } from '@/lib/utils';
import type { PatientMatchRequest } from '@/types/api';

const ALL = '__all__';

interface MatchFilters {
  query: string;
  condition: string;
  country: string;
  city: string;
  phase: string;
  status: string;
  limit: string;
}

const EMPTY_FILTERS: MatchFilters = {
  query: '',
  condition: '',
  country: '',
  city: '',
  phase: ALL,
  status: ALL,
  limit: '10',
};

/**
 * Run a profile-vs-criteria comparison and show the results.
 *
 * Matching evaluates the *published* eligibility criteria of retrieved studies
 * against the recorded profile. Proximity and recruitment status never count as
 * evidence of eligibility — that is always a three-state comparison (MATCH /
 * DOES_NOT_MATCH / UNKNOWN), and the final decision belongs to an investigator.
 */
export function MatchWorkbench() {
  const { patientId } = usePatientSession();
  const [filters, setFilters] = React.useState<MatchFilters>(EMPTY_FILTERS);
  const history = usePatientMatchHistory(5);

  const mutation = useMutation({
    mutationFn: (payload: PatientMatchRequest) =>
      matchPatient(patientId as string, payload),
  });

  function update<K extends keyof MatchFilters>(key: K, value: MatchFilters[K]) {
    setFilters((prev) => ({ ...prev, [key]: value }));
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const limit = Number(filters.limit);
    mutation.mutate({
      query: filters.query.trim() || null,
      condition: filters.condition.trim() || null,
      country: filters.country.trim() || null,
      city: filters.city.trim() || null,
      phase: filters.phase === ALL ? null : filters.phase,
      recruitment_status: filters.status === ALL ? null : filters.status,
      limit: Number.isFinite(limit) && limit > 0 ? limit : 10,
    });
  }

  function reset() {
    setFilters(EMPTY_FILTERS);
    mutation.reset();
  }

  const response = mutation.data;
  const error = mutation.error;

  return (
    <div className="space-y-8">
      <SafetyDisclaimer />
      <HospitalAvailabilityNotice />

      <Card>
        <CardContent className="p-6">
          <form onSubmit={submit} className="space-y-5">
            <div>
              <Label htmlFor="match-query">What would you like to match against? (optional)</Label>
              <Input
                id="match-query"
                autoComplete="off"
                className="mt-1.5 h-11"
                placeholder="e.g. Type 2 diabetes treatments, or leave blank to use your profile"
                value={filters.query}
                onChange={(event) => update('query', event.target.value)}
              />
              <p className="mt-1.5 text-xs text-muted-foreground">
                Used to retrieve candidate studies before your profile is compared against their
                criteria. Blank means the condition and location filters alone are used.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="match-condition">Condition</Label>
                <Input
                  id="match-condition"
                  value={filters.condition}
                  onChange={(event) => update('condition', event.target.value)}
                  placeholder="e.g. Type 2 Diabetes"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="match-country">Country</Label>
                <Input
                  id="match-country"
                  value={filters.country}
                  onChange={(event) => update('country', event.target.value)}
                  placeholder="e.g. India"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="match-city">City</Label>
                <Input
                  id="match-city"
                  value={filters.city}
                  onChange={(event) => update('city', event.target.value)}
                  placeholder="e.g. Pune"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="match-phase">Study phase</Label>
                <Select value={filters.phase} onValueChange={(value) => update('phase', value)}>
                  <SelectTrigger id="match-phase">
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
                <Label htmlFor="match-status">Recruitment status</Label>
                <Select value={filters.status} onValueChange={(value) => update('status', value)}>
                  <SelectTrigger id="match-status">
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
                <Label htmlFor="match-limit">Studies to compare</Label>
                <Input
                  id="match-limit"
                  type="number"
                  min={1}
                  max={25}
                  value={filters.limit}
                  onChange={(event) => update('limit', event.target.value)}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" disabled={mutation.isPending || !patientId}>
                {mutation.isPending ? (
                  <Loader2 className="animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles aria-hidden="true" />
                )}
                {mutation.isPending ? 'Comparing…' : 'Compare my profile'}
              </Button>
              {mutation.isSuccess || mutation.isError ? (
                <Button type="button" variant="ghost" onClick={reset}>
                  Clear
                </Button>
              ) : null}
            </div>
          </form>
        </CardContent>
      </Card>

      {error ? (
        <Alert variant="destructive">
          <AlertCircle aria-hidden="true" />
          <AlertTitle>{error instanceof ApiError ? error.title : 'The comparison could not run'}</AlertTitle>
          <AlertDescription>
            {error instanceof ApiError ? error.detail : 'Please try again in a moment.'}
          </AlertDescription>
        </Alert>
      ) : null}

      {mutation.isPending ? (
        <div className="space-y-4" aria-busy="true">
          <Skeleton className="h-6 w-64" />
          {[0, 1, 2].map((index) => (
            <Skeleton key={index} className="h-44 w-full" />
          ))}
        </div>
      ) : response ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {response.total_trials_evaluated > 0
                ? `${response.total_trials_evaluated} ${response.total_trials_evaluated === 1 ? 'study' : 'studies'} compared`
                : 'No studies were available to compare'}
            </p>
            {response.retrieval_partial ? (
              <Badge variant="unknown">Partial retrieval</Badge>
            ) : null}
          </div>

          <p className="rounded-md border border-primary/20 bg-primary-muted px-3 py-2 text-xs text-secondary-foreground">
            {response.notice}
          </p>

          {response.results.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title="No studies matched these filters"
              description="Try broadening the condition or removing a location or phase filter. Your profile has not changed."
            />
          ) : (
            <ul className="space-y-4">
              {response.results.map((match) => (
                <li key={match.evaluation_id}>
                  <TrialMatchCard match={match} />
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}

      <Separator />

      <section aria-labelledby="match-history-heading" className="space-y-4">
        <h2
          id="match-history-heading"
          className="flex items-center gap-2 text-lg font-semibold tracking-tight text-foreground"
        >
          <SlidersHorizontal className="size-4 text-muted-foreground" aria-hidden="true" />
          Recent comparisons
        </h2>

        {history.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : history.error ? (
          <QueryErrorState error={history.error} onRetry={() => void history.refetch()} />
        ) : history.data && history.data.items.length > 0 ? (
          <ul className="space-y-2">
            {history.data.items.map((item) => (
              <li key={item.evaluation_id}>
                <Card>
                  <Link
                    href={`/app/matches/${encodeURIComponent(item.evaluation_id)}`}
                    className="flex flex-wrap items-center gap-3 p-4 transition-colors hover:bg-secondary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-foreground">
                        {item.title ?? 'Untitled study'}
                      </span>
                      <span className="mt-0.5 block text-xs text-muted-foreground">
                        {registryLabel(item.registry_source)} · {item.registry_id} ·{' '}
                        {formatDateTime(item.evaluated_at)}
                      </span>
                    </span>
                    <span className="flex items-center gap-1.5">
                      <Badge variant="match">{item.match_count}</Badge>
                      <Badge variant="conflict">{item.does_not_match_count}</Badge>
                      <Badge variant="unknown">{item.unknown_count}</Badge>
                      <ArrowRight className="size-4 text-muted-foreground" aria-hidden="true" />
                    </span>
                  </Link>
                </Card>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            Comparisons you run will be listed here so you can revisit them.
          </p>
        )}
      </section>

      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <Search className="size-3.5" aria-hidden="true" />
        Results are ordered by retrieval relevance. Distance and recruitment status never override
        clinical relevance.
      </p>
    </div>
  );
}
