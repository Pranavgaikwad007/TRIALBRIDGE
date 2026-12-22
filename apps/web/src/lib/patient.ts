/**
 * Presentation helpers for structured patient profiles.
 *
 * These translate backend enums into user-facing labels and compute a *profile
 * completeness* indicator. Completeness counts only which pieces of information
 * have been supplied — it is NOT a health score, a risk score or any kind of
 * medical statistic, and missing information is never treated as a negative
 * finding.
 */

import type {
  FactConfidence,
  FactSource,
  FactStatus,
  FactType,
  PatientFact,
  PatientProfile,
  PatientProfileDetail,
} from '@/types/api';

/* ------------------------------------------------------------------ */
/* Option lists (mirror the backend enums — nothing is invented)       */
/* ------------------------------------------------------------------ */

export const SEX_OPTIONS: { value: string; label: string }[] = [
  { value: 'FEMALE', label: 'Female' },
  { value: 'MALE', label: 'Male' },
];

/**
 * The backend's sex criterion evaluator understands `MALE`/`FEMALE`; anything
 * else (or nothing) evaluates to UNKNOWN. "Prefer not to say" therefore omits
 * the value rather than storing a guess.
 */
export const SEX_PREFER_NOT_TO_SAY = '__unstated__';

export const FACT_SOURCE_OPTIONS: { value: FactSource; label: string }[] = [
  { value: 'PATIENT_REPORTED', label: 'Reported by the patient' },
  { value: 'CAREGIVER_REPORTED', label: 'Reported by a caregiver' },
  { value: 'CLINICIAN_RECORD', label: 'From a clinician record' },
  { value: 'LABORATORY_RECORD', label: 'From a laboratory record' },
  { value: 'DISCHARGE_SUMMARY', label: 'From a discharge summary' },
];

export const FACT_STATUS_OPTIONS: { value: FactStatus; label: string }[] = [
  { value: 'ACTIVE', label: 'Active / current' },
  { value: 'RESOLVED', label: 'Resolved' },
  { value: 'HISTORICAL', label: 'Historical' },
  { value: 'UNKNOWN', label: 'Not specified' },
];

export const FACT_CONFIDENCE_OPTIONS: { value: FactConfidence; label: string }[] = [
  { value: 'CERTAIN', label: 'Certain' },
  { value: 'PROBABLE', label: 'Probable' },
  { value: 'UNCERTAIN', label: 'Uncertain' },
  { value: 'UNKNOWN', label: 'Not specified' },
];

/** What a person may answer for each "do you have any…" question. */
export type SectionAnswer = 'unanswered' | 'none' | 'listed';

export const SECTION_ANSWER_OPTIONS: { value: SectionAnswer; label: string; hint: string }[] = [
  {
    value: 'listed',
    label: 'Yes — I will add details',
    hint: 'Add one entry per item. Only what you add is recorded.',
  },
  {
    value: 'none',
    label: 'No — nothing to report',
    hint: 'Recorded as “none reported”. It is not treated as a verified medical absence.',
  },
  {
    value: 'unanswered',
    label: 'Prefer not to answer',
    hint: 'Left as missing information, which may show as UNKNOWN in a comparison.',
  },
];

const FACT_TYPE_LABELS: Record<FactType, string> = {
  DEMOGRAPHIC: 'Demographic',
  CONDITION: 'Condition',
  MEDICATION: 'Medication',
  TREATMENT: 'Treatment',
  PROCEDURE: 'Procedure',
  LABORATORY: 'Laboratory measurement',
  MEDICAL_HISTORY: 'Medical history',
  ALLERGY: 'Allergy',
  OTHER: 'Other',
};

export function factTypeLabel(value: string | null | undefined): string {
  if (!value) return 'Information';
  return FACT_TYPE_LABELS[value as FactType] ?? humanizeFact(value);
}

export function sourceLabel(value: string | null | undefined): string {
  if (!value) return 'Source not stated';
  return (
    FACT_SOURCE_OPTIONS.find((option) => option.value === value)?.label ?? humanizeFact(value)
  );
}

export function sexLabel(value: string | null | undefined): string | null {
  if (!value) return null;
  if (value.toUpperCase() === 'FEMALE') return 'Female';
  if (value.toUpperCase() === 'MALE') return 'Male';
  return humanizeFact(value);
}

function humanizeFact(value: string): string {
  return value
    .toLowerCase()
    .split(/[_\s]+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

/* ------------------------------------------------------------------ */
/* Profile completeness                                                */
/* ------------------------------------------------------------------ */

export interface CompletenessSection {
  id: string;
  label: string;
  complete: boolean;
  /** A short explanation of what is still missing (or a confirmation). */
  hint: string;
}

export interface ProfileCompleteness {
  completed: number;
  total: number;
  percent: number;
  sections: CompletenessSection[];
}

interface CompletenessInput {
  age_years?: number | null;
  date_of_birth?: string | null;
  sex?: string | null;
  country?: string | null;
  city?: string | null;
  facts?: PatientFact[];
}

/**
 * Evaluate which information has been supplied. Missing sections stay
 * incomplete; they are never assumed to be "negative".
 */
export function profileCompleteness(profile: CompletenessInput | null | undefined): ProfileCompleteness {
  const facts = profile?.facts ?? [];
  const hasFact = (...types: FactType[]) => facts.some((fact) => types.includes(fact.fact_type));

  const basicsDone = Boolean(profile?.age_years != null || profile?.date_of_birth) && Boolean(profile?.sex);
  const locationDone = Boolean(profile?.country || profile?.city);

  const sections: CompletenessSection[] = [
    {
      id: 'basics',
      label: 'Basic information',
      complete: basicsDone,
      hint: basicsDone ? 'Age / date of birth and sex provided.' : 'Add age or date of birth, and sex.',
    },
    {
      id: 'location',
      label: 'Location',
      complete: locationDone,
      hint: locationDone ? 'A country or city is on record.' : 'Add where you live or would prefer care.',
    },
    {
      id: 'conditions',
      label: 'Medical conditions',
      complete: hasFact('CONDITION'),
      hint: hasFact('CONDITION') ? 'Conditions recorded.' : 'No conditions have been added.',
    },
    {
      id: 'history',
      label: 'Medical history',
      complete: hasFact('MEDICAL_HISTORY'),
      hint: hasFact('MEDICAL_HISTORY') ? 'History recorded.' : 'No medical history added.',
    },
    {
      id: 'treatments',
      label: 'Previous treatments',
      complete: hasFact('TREATMENT', 'PROCEDURE'),
      hint: hasFact('TREATMENT', 'PROCEDURE')
        ? 'Treatments recorded.'
        : 'No previous treatments added.',
    },
    {
      id: 'medications',
      label: 'Current medications',
      complete: hasFact('MEDICATION'),
      hint: hasFact('MEDICATION') ? 'Medications recorded.' : 'No medications added.',
    },
    {
      id: 'labs',
      label: 'Laboratory measurements',
      complete: hasFact('LABORATORY'),
      hint: hasFact('LABORATORY') ? 'Measurements recorded.' : 'No measurements added.',
    },
  ];

  const completed = sections.filter((section) => section.complete).length;
  const total = sections.length;

  return {
    completed,
    total,
    percent: Math.round((completed / total) * 100),
    sections,
  };
}

/** Group a profile's facts by their type for display. */
export function groupFactsByType(facts: PatientFact[]): { type: FactType; facts: PatientFact[] }[] {
  const order: FactType[] = [
    'CONDITION',
    'MEDICAL_HISTORY',
    'TREATMENT',
    'PROCEDURE',
    'MEDICATION',
    'LABORATORY',
    'ALLERGY',
    'DEMOGRAPHIC',
    'OTHER',
  ];
  return order
    .map((type) => ({ type, facts: facts.filter((fact) => fact.fact_type === type) }))
    .filter((group) => group.facts.length > 0);
}

/** Render a fact's value portion (numeric + unit, or free text). */
export function factValueLabel(fact: {
  value_numeric?: number | null;
  unit?: string | null;
  unit_normalized?: string | null;
  value_text?: string | null;
}): string | null {
  if (fact.value_numeric != null) {
    const unit = fact.unit_normalized ?? fact.unit;
    return unit ? `${fact.value_numeric} ${unit}` : String(fact.value_numeric);
  }
  return fact.value_text ?? null;
}

export type { PatientProfile, PatientProfileDetail };
