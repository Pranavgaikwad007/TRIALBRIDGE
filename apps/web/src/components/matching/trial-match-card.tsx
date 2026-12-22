'use client';

import { ChevronDown, Info, MapPin } from 'lucide-react';
import Link from 'next/link';

import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import { CriterionResultCard } from '@/components/matching/criterion-result';
import { RegistryStatusBadge } from '@/components/trials/status-badge';
import { phaseLabel, registryLabel } from '@/lib/trials';
import { formatDateTime } from '@/lib/utils';
import type { TrialMatch } from '@/types/api';

function CountPill({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span aria-hidden="true" className={`size-2 rounded-full ${tone}`} />
      <span className="font-semibold text-foreground">{value}</span>
      <span className="text-muted-foreground">{label}</span>
    </span>
  );
}

/**
 * One potentially relevant trial with its criterion-level breakdown.
 *
 * Counts describe the number of criteria that could be compared — they are NOT a
 * probability of eligibility, and no percentage is derived from them.
 */
export function TrialMatchCard({ match }: { match: TrialMatch }) {
  const phase = phaseLabel(match.study_phase);
  const location = [...match.locations, ...match.countries].filter(Boolean).slice(0, 3).join(' · ');

  return (
    <Card>
      <div className="space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <RegistryStatusBadge status={match.recruitment_status} />
          {phase ? <Badge variant="outline">{phase}</Badge> : null}
          <Badge variant="muted">{registryLabel(match.registry_source)}</Badge>
        </div>

        <div>
          <h3 className="text-base font-semibold leading-snug tracking-tight">
            <Link
              href={`/trials/${encodeURIComponent(match.registry_id)}?source=${encodeURIComponent(match.registry_source)}`}
              className="rounded-sm text-foreground underline-offset-4 hover:text-primary hover:underline focus-visible:outline-none"
            >
              {match.title}
            </Link>
          </h3>
          {location ? (
            <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-muted-foreground">
              <MapPin className="size-3.5" aria-hidden="true" />
              {location}
            </p>
          ) : null}
        </div>

        <p className="text-sm leading-relaxed text-muted-foreground">{match.summary_message}</p>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-md bg-secondary/50 px-3 py-2">
          <CountPill label="matched" value={match.match_count} tone="bg-match" />
          <CountPill label="conflicting" value={match.does_not_match_count} tone="bg-conflict" />
          <CountPill label="not yet determined" value={match.unknown_count} tone="bg-unknown" />
          <span className="ml-auto text-xs text-muted-foreground">
            {match.total_inclusion} inclusion · {match.total_exclusion} exclusion criteria
          </span>
        </div>

        <Accordion type="single" collapsible>
          <AccordionItem value="criteria" className="border-b-0">
            <AccordionTrigger className="py-1 text-sm text-primary">
              <span className="inline-flex items-center gap-2">
                View criterion-level evaluation
                <span className="text-muted-foreground">({match.criteria.length})</span>
              </span>
            </AccordionTrigger>
            <AccordionContent className="pt-3">
              <div className="space-y-3">
                {match.criteria.map((criterion) => (
                  <CriterionResultCard key={criterion.criterion_id} result={criterion} />
                ))}
              </div>
            </AccordionContent>
          </AccordionItem>
        </Accordion>

        {match.missing_information.length > 0 ? (
          <div className="rounded-md border border-unknown/30 bg-unknown-soft p-3">
            <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-unknown-foreground">
              <Info className="size-3.5" aria-hidden="true" />
              Information that could change these results
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-unknown-foreground">
              {match.missing_information.slice(0, 5).map((item, index) => (
                <li key={`${item.category}-${index}`}>{item.description}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
          <span>Evaluated {formatDateTime(match.evaluated_at)}</span>
          <Link
            href={`/app/matches/${encodeURIComponent(match.evaluation_id)}`}
            className="inline-flex items-center gap-1 rounded-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none"
          >
            Open full evaluation
            <ChevronDown className="-rotate-90 size-3.5" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </Card>
  );
}
