import { Info, ShieldCheck, TriangleAlert } from 'lucide-react';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import {
  CLINICAL_SAFETY_DISCLAIMER,
  HOSPITAL_AVAILABILITY_NOTICE,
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

export function HospitalAvailabilityNotice({ className }: { className?: string }) {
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
