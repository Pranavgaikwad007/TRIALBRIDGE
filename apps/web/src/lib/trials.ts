/**
 * Presentation helpers for trial data.
 *
 * These translate registry enum values into user-facing labels and *tone*
 * (colour). They never reinterpret a registry status as a medical or
 * participant-availability fact — a registry recruitment status is shown as-is,
 * and hospital-level availability is always labelled separately as UNVERIFIED
 * unless an authorised source confirmed it.
 */

export type Tone = 'positive' | 'caution' | 'neutral' | 'negative';

export interface StatusMeta {
  /** Human-readable label, e.g. "Recruiting". */
  label: string;
  tone: Tone;
  /** Spoken description for screen readers, clarifying what the status means. */
  description: string;
}

const REGISTRY_STATUS_META: Record<string, StatusMeta> = {
  RECRUITING: {
    label: 'Recruiting',
    tone: 'positive',
    description:
      'The registry record lists this study as actively recruiting participants.',
  },
  ENROLLING_BY_INVITATION: {
    label: 'Enrolling by invitation',
    tone: 'caution',
    description:
      'The registry record states participants are enrolled by invitation only; it is not openly recruiting.',
  },
  NOT_YET_RECRUITING: {
    label: 'Not yet recruiting',
    tone: 'neutral',
    description: 'The registry record states this study is not yet recruiting participants.',
  },
  ACTIVE_NOT_RECRUITING: {
    label: 'Active, not recruiting',
    tone: 'caution',
    description:
      'The study is ongoing but the registry record states it is not currently recruiting participants.',
  },
  COMPLETED: {
    label: 'Completed',
    tone: 'neutral',
    description: 'The registry record states this study has completed.',
  },
  SUSPENDED: {
    label: 'Suspended',
    tone: 'negative',
    description: 'The registry record states this study is suspended.',
  },
  TERMINATED: {
    label: 'Terminated',
    tone: 'negative',
    description: 'The registry record states this study has been terminated.',
  },
  WITHDRAWN: {
    label: 'Withdrawn',
    tone: 'negative',
    description: 'The registry record states this study has been withdrawn.',
  },
  UNKNOWN: {
    label: 'Status unknown',
    tone: 'neutral',
    description: 'The recruitment status could not be determined from the registry record.',
  },
};

export function registryStatusMeta(status: string | null | undefined): StatusMeta {
  if (!status) {
    return REGISTRY_STATUS_META.UNKNOWN;
  }
  return (
    REGISTRY_STATUS_META[status] ?? {
      label: humanize(status),
      tone: 'neutral',
      description: `The registry record reports the status "${humanize(status)}".`,
    }
  );
}

export type AvailabilityStatus =
  | 'UNVERIFIED'
  | 'CONFIRMED_OPEN'
  | 'CONFIRMED_CLOSED'
  | 'WAITLISTED';

const AVAILABILITY_META: Record<AvailabilityStatus, StatusMeta> = {
  UNVERIFIED: {
    label: 'Availability unverified',
    tone: 'neutral',
    description:
      'Hospital-level participant availability has not been verified through an authorised source.',
  },
  CONFIRMED_OPEN: {
    label: 'Confirmed open',
    tone: 'positive',
    description: 'An authorised source confirmed this site is currently accepting participants.',
  },
  CONFIRMED_CLOSED: {
    label: 'Confirmed closed',
    tone: 'negative',
    description: 'An authorised source confirmed this site is currently closed to participants.',
  },
  WAITLISTED: {
    label: 'Waitlisted',
    tone: 'caution',
    description: 'An authorised source reports this site is operating a waiting list.',
  },
};

export function availabilityMeta(status: string | null | undefined): StatusMeta {
  if (status && status in AVAILABILITY_META) {
    return AVAILABILITY_META[status as AvailabilityStatus];
  }
  return AVAILABILITY_META.UNVERIFIED;
}

/** Render study phase codes (e.g. `PHASE2`) more readably. */
export function phaseLabel(phase: string | null | undefined): string | null {
  if (!phase) return null;
  const normalized = phase.toUpperCase().replace(/\s+/g, '');
  const map: Record<string, string> = {
    EARLY_PHASE1: 'Early Phase 1',
    PHASE1: 'Phase 1',
    PHASE2: 'Phase 2',
    PHASE3: 'Phase 3',
    PHASE4: 'Phase 4',
    NA: 'Not applicable',
    NOT_APPLICABLE: 'Not applicable',
  };
  return map[normalized] ?? humanize(phase);
}

function humanize(value: string): string {
  return value
    .toLowerCase()
    .split(/[_\s]+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

/** Friendly registry display names for the `registry_source` codes. */
const REGISTRY_LABELS: Record<string, string> = {
  clinicaltrials_gov: 'ClinicalTrials.gov',
  ctri: 'Clinical Trials Registry — India (CTRI)',
  who_ictrp: 'WHO ICTRP',
};

export function registryLabel(code: string | null | undefined): string {
  if (!code) return 'Registry';
  return REGISTRY_LABELS[code] ?? humanize(code);
}

/**
 * Filter options.
 *
 * These are the canonical registry enumerations the backend accepts — no options
 * are invented, and free-text fields (country, condition) stay free-text because
 * the backend exposes no facet list.
 */
export const RECRUITMENT_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: 'RECRUITING', label: 'Recruiting' },
  { value: 'ENROLLING_BY_INVITATION', label: 'Enrolling by invitation' },
  { value: 'NOT_YET_RECRUITING', label: 'Not yet recruiting' },
  { value: 'ACTIVE_NOT_RECRUITING', label: 'Active, not recruiting' },
  { value: 'COMPLETED', label: 'Completed' },
  { value: 'SUSPENDED', label: 'Suspended' },
  { value: 'TERMINATED', label: 'Terminated' },
  { value: 'WITHDRAWN', label: 'Withdrawn' },
  { value: 'UNKNOWN', label: 'Status unknown' },
];

export const STUDY_PHASE_OPTIONS: { value: string; label: string }[] = [
  { value: 'EARLY_PHASE1', label: 'Early Phase 1' },
  { value: 'PHASE1', label: 'Phase 1' },
  { value: 'PHASE2', label: 'Phase 2' },
  { value: 'PHASE3', label: 'Phase 3' },
  { value: 'PHASE4', label: 'Phase 4' },
  { value: 'NA', label: 'Not applicable' },
];

export const SORT_OPTIONS: { value: 'best_match' | 'recently_updated'; label: string }[] = [
  { value: 'best_match', label: 'Best match' },
  { value: 'recently_updated', label: 'Recently updated' },
];
