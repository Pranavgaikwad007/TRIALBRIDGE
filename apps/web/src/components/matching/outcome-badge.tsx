import { CheckCircle2, HelpCircle, XCircle } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import type { EvaluationOutcome } from '@/types/api';
import { cn } from '@/lib/utils';

const OUTCOME_META: Record<
  EvaluationOutcome,
  { label: string; variant: 'match' | 'conflict' | 'unknown'; description: string }
> = {
  MATCH: {
    label: 'MATCH',
    variant: 'match',
    description: 'The provided information satisfies this published criterion.',
  },
  DOES_NOT_MATCH: {
    label: 'DOES_NOT_MATCH',
    variant: 'conflict',
    description: 'The provided information conflicts with this published criterion.',
  },
  UNKNOWN: {
    label: 'UNKNOWN',
    variant: 'unknown',
    description: 'Additional medical information is needed to evaluate this criterion.',
  },
};

export function OutcomeIcon({
  outcome,
  className,
}: {
  outcome: EvaluationOutcome;
  className?: string;
}) {
  const Icon =
    outcome === 'MATCH' ? CheckCircle2 : outcome === 'DOES_NOT_MATCH' ? XCircle : HelpCircle;
  return <Icon className={cn('size-5', className)} aria-hidden="true" />;
}

/**
 * Three-state criterion outcome.
 *
 * UNKNOWN is deliberately never styled as a success — an unevaluated criterion is
 * a request for more information, not a match. The outcome is never a clinical
 * verdict and is never expressed as a percentage.
 */
export function OutcomeBadge({
  outcome,
  className,
}: {
  outcome: EvaluationOutcome;
  className?: string;
}) {
  const meta = OUTCOME_META[outcome];
  return (
    <Badge variant={meta.variant} className={cn('font-semibold tracking-tight', className)}>
      <OutcomeIcon outcome={outcome} className="size-3.5" />
      <span>{meta.label}</span>
      <span className="sr-only"> — {meta.description}</span>
    </Badge>
  );
}

export function outcomeDescription(outcome: EvaluationOutcome): string {
  return OUTCOME_META[outcome].description;
}
