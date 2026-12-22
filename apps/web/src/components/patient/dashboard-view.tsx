'use client';

import {
  ArrowRight,
  Bookmark,
  ClipboardList,
  History,
  PencilLine,
  Sparkles,
  UserRound,
} from 'lucide-react';
import Link from 'next/link';

import { PageHeader, Section } from '@/components/common/page-header';
import { EmptyState, QueryErrorState } from '@/components/common/query-state';
import { SafetyDisclaimer } from '@/components/common/notices';
import { OutcomeBadge } from '@/components/matching/outcome-badge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { Skeleton } from '@/components/ui/skeleton';
import { usePatientMatchHistory, usePatientProfile } from '@/lib/hooks/use-patient';
import { useRecentSearches } from '@/lib/hooks/use-recent-searches';
import { useSavedTrials } from '@/lib/hooks/use-saved-trials';
import { profileCompleteness } from '@/lib/patient';
import { registryLabel } from '@/lib/trials';
import { formatDateTime } from '@/lib/utils';

/**
 * Patient workspace overview.
 *
 * Gives a single starting point: how complete the profile is, what matching is
 * available, and shortcuts back into recent activity. Counts are described as
 * recorded information — never as a health or eligibility score.
 */
export function DashboardView() {
  const profile = usePatientProfile();
  const history = usePatientMatchHistory(5);
  const { savedTrials } = useSavedTrials();
  const { recentSearches } = useRecentSearches();

  const completeness = profile.data ? profileCompleteness(profile.data) : null;

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <PageHeader
        eyebrow="Patient workspace"
        title={profile.data?.display_label || 'Your workspace'}
        description="Everything here relates to the profile you selected. Begin with your profile, then compare it against published study criteria."
        actions={
          <Button asChild>
            <Link href="/app/matches">
              <Sparkles aria-hidden="true" />
              Find matching trials
            </Link>
          </Button>
        }
      />

      <SafetyDisclaimer />

      {/* Profile summary */}
      <Section title="Your profile">
        {profile.isPending ? (
          <Skeleton className="h-40 w-full" />
        ) : profile.error ? (
          <QueryErrorState error={profile.error} onRetry={() => void profile.refetch()} />
        ) : profile.data && completeness ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <UserRound className="size-4 text-primary" aria-hidden="true" />
                Profile completion
              </CardTitle>
              <CardDescription>
                Which pieces of information matching can use have been supplied. This is not a health
                or risk score.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-foreground">
                    {completeness.completed} of {completeness.total} areas covered
                  </span>
                  <span className="text-muted-foreground">{completeness.percent}%</span>
                </div>
                <Progress
                  value={completeness.percent}
                  className="mt-2"
                  aria-label={`Profile completion ${completeness.percent} percent`}
                />
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <Badge variant="muted">{profile.data.fact_count} recorded entries</Badge>
                <Badge variant="secondary">Version {profile.data.profile_version}</Badge>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button asChild variant="outline" size="sm">
                  <Link href="/app/profile">
                    <PencilLine aria-hidden="true" />
                    Edit information
                  </Link>
                </Button>
                <Button asChild variant="outline" size="sm">
                  <Link href="/app/medical">
                    <ClipboardList aria-hidden="true" />
                    Medical information
                  </Link>
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : null}
      </Section>

      {/* Recent matches */}
      <Section
        title="Recent comparisons"
        description="Studies your profile has been compared against, most recent first."
        actions={
          <Link
            href="/app/matches"
            className="inline-flex items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            All matching
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        }
      >
        {history.isPending ? (
          <Skeleton className="h-28 w-full" />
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
                    <span className="flex items-center gap-2">
                      <Badge variant="match">{item.match_count} matched</Badge>
                      <Badge variant="conflict">{item.does_not_match_count} conflicting</Badge>
                      <Badge variant="unknown">{item.unknown_count} undetermined</Badge>
                    </span>
                  </Link>
                </Card>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={Sparkles}
            title="No comparisons yet"
            description="Run a match to compare your profile against the published eligibility criteria of relevant studies."
            action={
              <Button asChild>
                <Link href="/app/matches">Find matching trials</Link>
              </Button>
            }
          />
        )}
      </Section>

      {/* Shortcuts */}
      <div className="grid gap-6 sm:grid-cols-2">
        <Section title="Saved trials">
          <Card>
            <CardContent className="space-y-3 p-6">
              <p className="flex items-center gap-2 text-sm text-foreground">
                <Bookmark className="size-4 text-primary" aria-hidden="true" />
                {savedTrials.length === 0
                  ? 'No trials saved yet'
                  : `${savedTrials.length} ${savedTrials.length === 1 ? 'trial' : 'trials'} saved`}
              </p>
              <p className="text-xs text-muted-foreground">
                Saved trials are bookmarks kept in this browser, not on the server.
              </p>
              <Button asChild variant="outline" size="sm">
                <Link href="/app/saved">View saved trials</Link>
              </Button>
            </CardContent>
          </Card>
        </Section>

        <Section title="Recent searches">
          <Card>
            <CardContent className="space-y-3 p-6">
              <p className="flex items-center gap-2 text-sm text-foreground">
                <History className="size-4 text-primary" aria-hidden="true" />
                {recentSearches.length === 0
                  ? 'No recent searches'
                  : `${recentSearches.length} recent ${recentSearches.length === 1 ? 'search' : 'searches'}`}
              </p>
              {recentSearches.length > 0 ? (
                <ul className="flex flex-wrap gap-1.5">
                  {recentSearches.slice(0, 4).map((entry) => (
                    <li key={entry.query}>
                      <Link
                        href={`/trials?q=${encodeURIComponent(entry.query)}`}
                        className="rounded-full border border-border bg-card px-2.5 py-0.5 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
                      >
                        {entry.query}
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Searches you run in trial discovery appear here for quick re-use.
                </p>
              )}
              <Button asChild variant="outline" size="sm">
                <Link href="/trials">Search trials</Link>
              </Button>
            </CardContent>
          </Card>
        </Section>
      </div>

      {history.data && history.data.items.length > 0 ? (
        <p className="text-xs leading-relaxed text-muted-foreground">
          Outcome counts describe criteria that could be compared with the information you provided.
          An undetermined criterion is a request for more information — not a failed requirement.
          <span className="ml-1 inline-flex align-middle">
            <OutcomeBadge outcome="UNKNOWN" className="scale-90" />
          </span>
        </p>
      ) : null}
    </div>
  );
}
