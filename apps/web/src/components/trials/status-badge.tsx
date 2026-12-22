import { Badge } from '@/components/ui/badge';
import { type Tone, availabilityMeta, registryStatusMeta } from '@/lib/trials';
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

function StatusPill({
  label,
  tone,
  description,
  className,
}: {
  label: string;
  tone: Tone;
  description: string;
  className?: string;
}) {
  return (
    <Badge variant={TONE_VARIANT[tone]} className={cn('font-medium', className)}>
      <span aria-hidden="true" className={cn('size-1.5 rounded-full', TONE_DOT[tone])} />
      <span>{label}</span>
      <span className="sr-only"> — {description}</span>
    </Badge>
  );
}

/**
 * Registry recruitment status.
 *
 * IMPORTANT: `ACTIVE_NOT_RECRUITING` is deliberately rendered distinctly from
 * `RECRUITING` so a study that is *not* enrolling is never shown as open.
 */
export function RegistryStatusBadge({
  status,
  className,
}: {
  status: string | null | undefined;
  className?: string;
}) {
  const meta = registryStatusMeta(status);
  return (
    <StatusPill label={meta.label} tone={meta.tone} description={meta.description} className={className} />
  );
}

/**
 * Hospital-level participant availability. Rendered with a leading "Site:"
 * prefix so it is never confused with the registry recruitment status.
 */
export function AvailabilityBadge({
  status,
  className,
}: {
  status: string | null | undefined;
  className?: string;
}) {
  const meta = availabilityMeta(status);
  return (
    <StatusPill
      label={`Site: ${meta.label}`}
      tone={meta.tone}
      description={meta.description}
      className={className}
    />
  );
}
