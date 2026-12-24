import { Info, ShieldCheck, TriangleAlert } from 'lucide-react';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import {
  CLINICAL_SAFETY_DISCLAIMER,
  HOSPITAL_AVAILABILITY_NOTICE,
  HOSPITAL_AVAILABILITY_NOTICE_SUMMARY,
  SYNTHETIC_DATA_NOTICE,
} from '@/lib/api/config';
import { cn } from '@/lib/utils';

/**
 * Reusable safety notices.
 *
 * These mirror the wording the backend uses on its own response envelopes so the
 * UI and API never contradict each other about what a result means.
 */

export function SafetyDisclaimer({ className }: { className?: string }) {
  return (
    <Alert variant="info" className={cn(className)}>
      <ShieldCheck aria-hidden="true" />
      <AlertTitle>Informational only — not an eligibility decision</AlertTitle>
      <AlertDescription>{CLINICAL_SAFETY_DISCLAIMER}</AlertDescription>
    </Alert>
  );
}

export function HospitalAvailabilityNotice({
  className,
  variant = 'default',
}: {
  className?: string;
  variant?: 'default' | 'compact';
}) {
  if (variant === 'compact') {
    return (
      <div
        role="note"
        aria-label="About recruitment status"
        className={cn(
          'flex items-start gap-2.5 rounded-lg border border-border bg-muted/50 px-3.5 py-2.5 text-sm leading-relaxed text-muted-foreground sm:px-4',
          className,
        )}
      >
        <Info className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
        <p className="min-w-0">
          <span className="font-medium text-foreground">About recruitment status: </span>
          {HOSPITAL_AVAILABILITY_NOTICE_SUMMARY}
        </p>
      </div>
    );
  }

  return (
    <Alert variant="warning" className={cn(className)}>
      <TriangleAlert aria-hidden="true" />
      <AlertTitle>Registry status is not site availability</AlertTitle>
      <AlertDescription>{HOSPITAL_AVAILABILITY_NOTICE}</AlertDescription>
    </Alert>
  );
}

export function SyntheticDataNotice({ className }: { className?: string }) {
  return (
    <Alert variant="accent" className={cn(className)}>
      <Info aria-hidden="true" />
      <AlertTitle>Development build — synthetic data only</AlertTitle>
      <AlertDescription>{SYNTHETIC_DATA_NOTICE}</AlertDescription>
    </Alert>
  );
}
