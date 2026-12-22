import { FileText, Quote } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { OutcomeBadge } from '@/components/matching/outcome-badge';
import { humanizeEnum } from '@/lib/utils';
import type { CriterionResult } from '@/types/api';
import { cn } from '@/lib/utils';

const OUTCOME_BORDER: Record<CriterionResult['outcome'], string> = {
  MATCH: 'border-l-match',
  DOES_NOT_MATCH: 'border-l-conflict',
  UNKNOWN: 'border-l-unknown',
};

/**
 * One criterion's evaluation.
 *
 * The original registry wording is always shown verbatim — the normalised
 * description and the outcome are additions, never replacements. Evidence lists
 * the patient facts (and their source) that informed the comparison.
 */
export function CriterionResultCard({
  result,
  className,
}: {
  result: CriterionResult;
  className?: string;
}) {
  const isExclusion = result.classification === 'EXCLUSION';

  return (
    <article
      className={cn(
        'rounded-md border border-border border-l-4 bg-card p-4 shadow-card',
        OUTCOME_BORDER[result.outcome],
        className,
      )}
    >
      <header className="flex flex-wrap items-center gap-2">
        <Badge variant={isExclusion ? 'conflict' : 'outline'}>
          {isExclusion ? 'Exclusion' : 'Inclusion'}
        </Badge>
        <Badge variant="muted">{humanizeEnum(result.category)}</Badge>
        <span className="ml-auto">
          <OutcomeBadge outcome={result.outcome} />
        </span>
      </header>

      <div className="mt-3 space-y-3">
        <p className="text-sm leading-relaxed text-foreground">{result.explanation}</p>

        {result.normalized_description ? (
          <p className="text-sm text-muted-foreground">
            <span className="font-medium text-foreground">Interpreted as: </span>
            {result.normalized_description}
          </p>
        ) : null}

        <blockquote className="rounded-md bg-secondary/60 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            <Quote className="size-3.5" aria-hidden="true" />
            Original registry wording
          </p>
          <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-foreground">
            {result.original_text}
          </p>
        </blockquote>

        {result.evidence.length > 0 ? (
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Evidence
            </p>
            <ul className="mt-1.5 space-y-1.5">
              {result.evidence.map((evidence, index) => (
                <li
                  key={`${evidence.evidence_type}-${index}`}
                  className="flex items-start gap-2 text-sm text-muted-foreground"
                >
                  <FileText className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {evidence.description}
                    {evidence.fact_display ? (
                      <span className="text-foreground"> — {evidence.fact_display}</span>
                    ) : null}
                    {evidence.source ? (
                      <span className="text-muted-foreground"> (source: {humanizeEnum(evidence.source)})</span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground">
            No patient information was available to cite for this criterion.
          </p>
        )}
      </div>
    </article>
  );
}
