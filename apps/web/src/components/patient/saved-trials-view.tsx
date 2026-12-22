'use client';

import { Bookmark, BookmarkX, CalendarClock, MapPin, Trash2 } from 'lucide-react';
import Link from 'next/link';

import { PageHeader } from '@/components/common/page-header';
import { SyntheticDataNotice } from '@/components/common/notices';
import { EmptyState } from '@/components/common/query-state';
import { RegistryStatusBadge } from '@/components/trials/status-badge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { useSavedTrials } from '@/lib/hooks/use-saved-trials';
import { phaseLabel, registryLabel } from '@/lib/trials';
import { formatDate } from '@/lib/utils';

/**
 * Browser-local saved trials.
 *
 * These are bookmarks, not server state: the backend has no saved-trials
 * endpoint. The status shown is the registry status at the time of saving —
 * opening a trial always re-reads the live registry record.
 */
export function SavedTrialsView() {
  const { savedTrials, removeTrial, clearSavedTrials } = useSavedTrials();

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <PageHeader
        eyebrow="Patient workspace"
        title="Saved trials"
        description="Studies you bookmarked while exploring. Saved items live in this browser only."
        actions={
          savedTrials.length > 0 ? (
            <Button variant="outline" onClick={clearSavedTrials}>
              <Trash2 aria-hidden="true" />
              Clear all
            </Button>
          ) : undefined
        }
      />

      <SyntheticDataNotice />

      {savedTrials.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title="No saved trials yet"
          description="Use the “Save” button on any trial to keep it here for later. Bookmarks stay in this browser."
          action={
            <Button asChild>
              <Link href="/trials">Browse trials</Link>
            </Button>
          }
        />
      ) : (
        <ul className="space-y-4">
          {savedTrials.map((trial) => {
            const id = `${trial.registrySource}:${trial.registryId}`;
            const phase = phaseLabel(trial.studyPhase);
            const location = [...trial.countries].filter(Boolean).slice(0, 3).join(' · ');
            return (
              <li key={id}>
                <Card>
                  <article className="flex flex-col gap-3 p-5">
                    <div className="flex flex-wrap items-center gap-2">
                      <RegistryStatusBadge status={trial.recruitmentStatus} />
                      {phase ? <Badge variant="outline">{phase}</Badge> : null}
                      <Badge variant="muted">{registryLabel(trial.registrySource)}</Badge>
                    </div>

                    <h3 className="text-base font-semibold leading-snug tracking-tight">
                      <Link
                        href={`/trials/${encodeURIComponent(trial.registryId)}?source=${encodeURIComponent(trial.registrySource)}`}
                        className="rounded-sm text-foreground underline-offset-4 hover:text-primary hover:underline focus-visible:outline-none"
                      >
                        {trial.title}
                      </Link>
                    </h3>

                    <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
                      {location ? (
                        <span className="inline-flex items-center gap-1.5">
                          <MapPin className="size-3.5" aria-hidden="true" />
                          {location}
                        </span>
                      ) : null}
                      <span className="inline-flex items-center gap-1.5">
                        <CalendarClock className="size-3.5" aria-hidden="true" />
                        Saved {formatDate(trial.savedAt)}
                      </span>
                      <span className="font-mono text-[0.7rem] text-muted-foreground/80">
                        {trial.registryId}
                      </span>
                    </div>

                    <div className="mt-1 flex flex-wrap items-center gap-2 border-t border-border pt-3">
                      <Button asChild variant="outline" size="sm">
                        <Link
                          href={`/trials/${encodeURIComponent(trial.registryId)}?source=${encodeURIComponent(trial.registrySource)}`}
                        >
                          Open trial
                        </Link>
                      </Button>
                      {trial.sourceUrl ? (
                        <Button asChild variant="ghost" size="sm">
                          <a href={trial.sourceUrl} target="_blank" rel="noopener noreferrer">
                            Registry record
                          </a>
                        </Button>
                      ) : null}
                      <Button
                        variant="ghost"
                        size="sm"
                        className="ml-auto text-muted-foreground hover:text-destructive"
                        onClick={() => removeTrial(id)}
                        aria-label={`Remove ${trial.title} from saved trials`}
                      >
                        <BookmarkX aria-hidden="true" />
                        Remove
                      </Button>
                    </div>
                  </article>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
