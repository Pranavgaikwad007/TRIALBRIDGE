import { Badge } from '@/components/ui/badge';
import { verificationMeta } from '@/lib/geo';
import type { Tone } from '@/lib/trials';
import { cn } from '@/lib/utils';

const TONE_VARIANT: Record<Tone, 'match' | 'unknown' | 'secondary' | 'conflict'> = {
  positive: 'match',
  caution: 'unknown',
  neutral: 'secondary',
  negative: 'conflict',
};

const TONE_DOT: Record<Tone, string> = {
  positive: 'bg-match',
  caution: 'bg-unknown',
  neutral: 'bg-muted-foreground',
  negative: 'bg-conflict',
};

/**
 * Displays how a research centre *record* is verified.
 *
 * Never conveys participant availability — a verified centre may still have no
 * open slots, and a registry-reported centre is never shown as confirmed open.
 */
export function VerificationBadge({
  status,
  compact = false,
  className,
}: {
  status: string | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  const meta = verificationMeta(status);
  return (
    <Badge variant={TONE_VARIANT[meta.tone]} className={cn('font-medium', className)}>
      <span aria-hidden="true" className={cn('size-1.5 rounded-full', TONE_DOT[meta.tone])} />
      <span>{compact ? meta.short : meta.label}</span>
      <span className="sr-only"> — {meta.description}</span>
    </Badge>
  );
}
