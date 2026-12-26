import { ArrowUpRight, CalendarClock, MapPin, Navigation } from 'lucide-react';
import Link from 'next/link';

import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { SaveTrialButton } from '@/components/trials/save-trial-button';
import { RegistryStatusBadge } from '@/components/trials/status-badge';
import { formatDistanceKm } from '@/lib/geo';
import type { TrialCardData } from '@/lib/trial-mappers';
import { phaseLabel, registryLabel } from '@/lib/trials';
import { formatDate, truncate } from '@/lib/utils';

function trialHref(trial: TrialCardData): string {
  const params = new URLSearchParams({ source: trial.registrySource });
  return `/trials/${encodeURIComponent(trial.registryId)}?${params.toString()}`;
}

function locationLabel(trial: TrialCardData): string | null {
  const parts = [...(trial.locations ?? []), ...(trial.countries ?? [])].filter(Boolean);
  const unique = Array.from(new Set(parts));
  if (unique.length === 0) return null;
  if (unique.length <= 2) return unique.join(' · ');
  return `${unique.slice(0, 2).join(' · ')} +${unique.length - 2} more`;
}

/**
 * A single clinical trial result.
 *
 * Displays registry recruitment status distinctly from any site-level
 * availability (which is never assumed here), plus the registry source and the
 * record's last-updated information so the person can judge freshness.
 */
export function TrialCard({ trial, className }: { trial: TrialCardData; className?: string }) {
  const phase = phaseLabel(trial.studyPhase);
  const location = locationLabel(trial);
  const updated = trial.registryLastUpdatedRaw ?? trial.registryLastUpdatedDate;

  return (
    <Card className={className ? `${className} transition-all duration-200 hover:border-royal/25 hover:shadow-raised` : 'transition-all duration-200 hover:border-royal/25 hover:shadow-raised'}>
      <article className="flex flex-col gap-3 p-6">
        <div className="flex flex-wrap items-center gap-2">
          <RegistryStatusBadge status={trial.recruitmentStatus} />
          {phase ? <Badge variant="outline">{phase}</Badge> : null}
          <Badge variant="muted">{registryLabel(trial.registrySource)}</Badge>
          {formatDistanceKm(trial.distanceKm) ? (
            <Badge variant="outline" className="gap-1 font-medium">
              <Navigation className="size-3" aria-hidden="true" />
              {formatDistanceKm(trial.distanceKm)}
            </Badge>
          ) : null}
        </div>

        <h3 className="font-serif text-xl font-medium leading-snug tracking-[-0.015em]">
          <Link
            href={trialHref(trial)}
            className="rounded-sm text-royal-night underline-offset-4 hover:text-royal hover:underline focus-visible:outline-none"
          >
            {trial.title}
          </Link>
        </h3>

        {trial.conditions.length > 0 ? (
          <ul className="flex flex-wrap gap-1.5" aria-label="Conditions">
            {trial.conditions.slice(0, 3).map((condition) => (
              <li key={condition}>
                <Badge variant="secondary">{condition}</Badge>
              </li>
            ))}
          </ul>
        ) : null}

        {trial.briefSummary ? (
          <p className="text-sm leading-relaxed text-muted-foreground">
            {truncate(trial.briefSummary, 220)}
          </p>
        ) : null}

        <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
          {location ? (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="size-3.5" aria-hidden="true" />
              <span>{location}</span>
            </span>
          ) : null}
          <span className="inline-flex items-center gap-1.5">
            <CalendarClock className="size-3.5" aria-hidden="true" />
            <span>
              Registry updated {updated ? formatDate(updated) : 'date not reported'}
            </span>
          </span>
          <span className="font-mono text-[0.7rem] text-muted-foreground/80">
            {trial.registryId}
          </span>
        </div>

        <div className="mt-1 flex flex-wrap items-center gap-2 border-t border-border pt-3">
          <SaveTrialButton
            trial={{
              registryId: trial.registryId,
              registrySource: trial.registrySource,
              title: trial.title,
              conditions: trial.conditions,
              recruitmentStatus: trial.recruitmentStatus,
              studyPhase: trial.studyPhase,
              countries: trial.countries,
              registryLastUpdatedRaw: trial.registryLastUpdatedRaw,
              sourceUrl: trial.sourceUrl,
            }}
          />
          <Link
            href={trialHref(trial)}
            className="inline-flex h-9 items-center rounded-md px-3 text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none"
          >
            View trial details
          </Link>
          {trial.sourceUrl ? (
            <a
              href={trial.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
            >
              Registry record
              <ArrowUpRight className="size-3.5" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </article>
    </Card>
  );
}
