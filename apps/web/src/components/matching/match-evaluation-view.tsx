'use client';

import { ArrowLeft, ArrowUpRight, Info } from 'lucide-react';
import Link from 'next/link';

import { PageHeader, Section } from '@/components/common/page-header';
import { SafetyDisclaimer } from '@/components/common/notices';
import { QueryErrorState } from '@/components/common/query-state';
import { CriterionResultCard } from '@/components/matching/criterion-result';
import { RegistryStatusBadge } from '@/components/trials/status-badge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useMatchEvaluation } from '@/lib/hooks/use-patient';
import { registryLabel } from '@/lib/trials';
import { formatDateTime } from '@/lib/utils';

function CountPill({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <span aria-hidden="true" className={`size-2 rounded-full ${tone}`} />
      <span className="font-semibold text-foreground">{value}</span>
      <span className="text-muted-foreground">{label}</span>
    </span>
  );
}

/**
 * Full criterion-level view of a single stored comparison.
 *
 * Every criterion shows its original registry wording alongside the interpreted
 * outcome and the evidence used. Outcome counts are descriptive, never a
 * percentage or a probability of eligibility.
 */
export function MatchEvaluationView({ evaluationId }: { evaluationId: string }) {
  const { data, isPending, error, refetch } = useMatchEvaluation(evaluationId);

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <Button asChild variant="ghost" size="sm" className="-ml-2">
        <Link href="/app/matches">
          <ArrowLeft aria-hidden="true" />
          Back to matching
        </Link>
      </Button>

      {isPending ? (
        <div className="space-y-4" aria-busy="true">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : error ? (
        <QueryErrorState error={error} onRetry={() => void refetch()} />
      ) : data ? (
        <>
          <PageHeader
            eyebrow="Stored comparison"
            title={data.title}
            description={
              <span>
                {registryLabel(data.registry_source)} · {data.registry_id} · evaluated{' '}
                {formatDateTime(data.evaluated_at)}
              </span>
            }
            actions={
              <Button asChild variant="outline">
                <Link
                  href={`/trials/${encodeURIComponent(data.registry_id)}?source=${encodeURIComponent(data.registry_source)}`}
                >
                  Open trial record
                  <ArrowUpRight aria-hidden="true" />
                </Link>
              </Button>
            }
          />

          <SafetyDisclaimer />

          <Card>
            <CardContent className="space-y-4 p-6">
              <div className="flex flex-wrap items-center gap-2">
                <RegistryStatusBadge status={data.status} />
                <Badge variant="muted">Version {data.evaluation_version}</Badge>
                <Badge variant="secondary">Profile v{data.patient_profile_version}</Badge>
              </div>

              <p className="text-sm leading-relaxed text-muted-foreground">{data.summary_message}</p>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-md bg-secondary/50 px-3 py-2">
                <CountPill label="matched" value={data.match_count} tone="bg-match" />
                <CountPill label="conflicting" value={data.does_not_match_count} tone="bg-conflict" />
                <CountPill label="not yet determined" value={data.unknown_count} tone="bg-unknown" />
                <span className="ml-auto text-xs text-muted-foreground">
                  {data.total_inclusion} inclusion · {data.total_exclusion} exclusion criteria
                </span>
              </div>

              {data.search_query ? (
                <p className="text-xs text-muted-foreground">
                  Retrieved using the query “{data.search_query}”.
                </p>
              ) : null}
            </CardContent>
          </Card>

          {data.missing_information.length > 0 ? (
            <Section
              title="Information that could change these results"
              description="Recording any of the following may resolve criteria that are currently undetermined."
            >
              <Card>
                <CardContent className="p-6">
                  <ul className="space-y-2">
                    {data.missing_information.map((item, index) => (
                      <li key={`${item.category}-${index}`} className="flex items-start gap-2 text-sm">
                        <Info className="mt-0.5 size-4 shrink-0 text-unknown-foreground" aria-hidden="true" />
                        <span>
                          <span className="text-foreground">{item.description}</span>
                          <span className="ml-1 text-xs text-muted-foreground">
                            ({registryLabel(data.registry_source)} criterion category: {item.category})
                          </span>
                        </span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </Section>
          ) : null}

          <Section
            title="Criterion-level evaluation"
            description="Each criterion shows the original registry wording, how it was interpreted, and the evidence used."
          >
            <div className="space-y-3">
              {data.criteria.map((criterion) => (
                <CriterionResultCard key={criterion.criterion_id} result={criterion} />
              ))}
            </div>
          </Section>

          <p className="rounded-md border border-primary/20 bg-primary-muted px-3 py-2 text-xs text-secondary-foreground">
            {data.notice}
          </p>
        </>
      ) : null}
    </div>
  );
}
