/**
 * Onboarding form contract.
 *
 * Kept separate from the form component so the validation rules and the
 * payload mapping can be unit-tested without rendering React.
 *
 * Two rules drive the design:
 *  1. Unanswered questions are never treated as negative answers. Each section
 *     is explicitly `unanswered`, `none` or `listed`, and only `listed`
 *     produces facts.
 *  2. Nothing is sent that the person did not enter — no defaults are invented
 *     for medical values.
 */

import { z } from 'zod';

import { SEX_PREFER_NOT_TO_SAY } from '@/lib/patient';
import type {
  FactSource,
  FactStatus,
  FactType,
  PatientFactCreate,
  PatientProfileCreate,
} from '@/types/api';

export const ANSWER_VALUES = ['unanswered', 'none', 'listed'] as const;
export type SectionAnswer = (typeof ANSWER_VALUES)[number];

export const REPORTER_VALUES = ['PATIENT_REPORTED', 'CAREGIVER_REPORTED'] as const;
export type Reporter = (typeof REPORTER_VALUES)[number];

export const factRowSchema = z.object({
  display: z.string().max(2000),
  status: z.string(),
  onset_date: z.string(),
  value_numeric: z.string(),
  unit: z.string(),
  measured_at: z.string(),
});

export type FactRow = z.infer<typeof factRowSchema>;

const answerSchema = z.enum(ANSWER_VALUES);

/** Section name → the form field holding its rows. */
export const FACT_SECTIONS = [
  {
    name: 'conditions',
    answer: 'conditionsAnswer',
    factType: 'CONDITION',
    title: 'Medical conditions',
    question: 'Have you been diagnosed with any medical conditions?',
    why: 'Conditions are compared against the “condition” and diagnosis criteria of each study.',
    placeholder: 'e.g. Type 2 diabetes',
    showOnset: true,
    showMeasuredAt: false,
    showValue: false,
  },
  {
    name: 'history',
    answer: 'historyAnswer',
    factType: 'MEDICAL_HISTORY',
    title: 'Medical history',
    question: 'Is there relevant medical history you want to include?',
    why: 'Some studies exclude people with particular prior events, so history can change a comparison.',
    placeholder: 'e.g. Myocardial infarction in 2019',
    showOnset: true,
    showMeasuredAt: false,
    showValue: false,
  },
  {
    name: 'treatments',
    answer: 'treatmentsAnswer',
    factType: 'TREATMENT',
    title: 'Previous treatments',
    question: 'Have you had any previous treatments or procedures?',
    why: 'Many studies specify which prior treatments are allowed or excluded.',
    placeholder: 'e.g. Metformin therapy',
    showOnset: true,
    showMeasuredAt: false,
    showValue: false,
  },
  {
    name: 'medications',
    answer: 'medicationsAnswer',
    factType: 'MEDICATION',
    title: 'Current medications',
    question: 'Are you currently taking any medications?',
    why: 'Concomitant medication rules are common in study criteria.',
    placeholder: 'e.g. Atorvastatin 20 mg',
    showOnset: false,
    showMeasuredAt: false,
    showValue: false,
  },
  {
    name: 'labs',
    answer: 'labsAnswer',
    factType: 'LABORATORY',
    title: 'Relevant laboratory measurements',
    question: 'Do you have any recent laboratory measurements to share?',
    why: 'Studies often require a specific value range, such as a particular HbA1c or eGFR.',
    placeholder: 'e.g. HbA1c',
    showOnset: false,
    showMeasuredAt: true,
    showValue: true,
  },
] as const satisfies readonly {
  name: FactSectionName;
  answer: AnswerFieldName;
  factType: FactType;
  title: string;
  question: string;
  why: string;
  placeholder: string;
  showOnset: boolean;
  showMeasuredAt: boolean;
  showValue: boolean;
}[];

export type FactSectionName = 'conditions' | 'history' | 'treatments' | 'medications' | 'labs';
export type AnswerFieldName =
  | 'conditionsAnswer'
  | 'historyAnswer'
  | 'treatmentsAnswer'
  | 'medicationsAnswer'
  | 'labsAnswer';

/** Human labels for the tri-state answer, used in the review step. */
export const ANSWER_SUMMARY: Record<SectionAnswer, { label: string; detail: string }> = {
  listed: { label: 'Details provided', detail: 'The entries you added will be recorded.' },
  none: {
    label: 'None reported',
    detail: 'Nothing is recorded. This is not stored as a verified absence.',
  },
  unanswered: {
    label: 'Not answered',
    detail: 'Left as missing information, which may show as UNKNOWN in a comparison.',
  },
};

const ageRefinement = (value: string) => value.trim() === '' || /^\d{1,3}$/.test(value.trim());

export const onboardingSchema = z
  .object({
    display_label: z.string().max(200),
    age_years: z
      .string()
      .refine(ageRefinement, { message: 'Enter your age as a whole number of years.' })
      .refine((value) => value.trim() === '' || Number(value) <= 130, {
        message: 'Age must be 130 or less.',
      }),
    date_of_birth: z
      .string()
      .refine((value) => value === '' || !Number.isNaN(Date.parse(value)), {
        message: 'Enter a valid date.',
      })
      .refine(
        (value) => value === '' || Date.parse(value) <= Date.now(),
        { message: 'Date of birth cannot be in the future.' },
      ),
    sex: z.string(),
    country: z.string().max(160),
    city: z.string().max(160),
    region: z.string().max(160),
    reporter: z.enum(REPORTER_VALUES),

    conditionsAnswer: answerSchema,
    conditions: z.array(factRowSchema),
    historyAnswer: answerSchema,
    history: z.array(factRowSchema),
    treatmentsAnswer: answerSchema,
    treatments: z.array(factRowSchema),
    medicationsAnswer: answerSchema,
    medications: z.array(factRowSchema),
    labsAnswer: answerSchema,
    labs: z.array(factRowSchema),

    consent: z.boolean(),
  })
  .superRefine((values, ctx) => {
    for (const section of FACT_SECTIONS) {
      const answer = values[section.answer];
      const rows = values[section.name] as FactRow[];
      if (answer !== 'listed') continue;

      const populated = rows.filter((row) => row.display.trim() !== '');
      if (populated.length === 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: [section.name],
          message: 'Add at least one entry, or choose a different answer.',
        });
      }

      rows.forEach((row, index) => {
        if (row.display.trim() === '') {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: [section.name, index, 'display'],
            message: 'Describe this entry, or remove the blank row.',
          });
        }
        if (section.showValue && row.value_numeric.trim() !== '' && Number.isNaN(Number(row.value_numeric))) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: [section.name, index, 'value_numeric'],
            message: 'Enter a number.',
          });
        }
      });
    }

    if (!values.consent) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['consent'],
        message: 'Please confirm you understand how this information is used.',
      });
    }
  });

export type OnboardingValues = z.infer<typeof onboardingSchema>;

export const emptyFactRow = (): FactRow => ({
  display: '',
  status: '',
  onset_date: '',
  value_numeric: '',
  unit: '',
  measured_at: '',
});

export const onboardingDefaultValues: OnboardingValues = {
  display_label: '',
  age_years: '',
  date_of_birth: '',
  sex: SEX_PREFER_NOT_TO_SAY,
  country: '',
  city: '',
  region: '',
  reporter: 'PATIENT_REPORTED',
  conditionsAnswer: 'unanswered',
  conditions: [],
  historyAnswer: 'unanswered',
  history: [],
  treatmentsAnswer: 'unanswered',
  treatments: [],
  medicationsAnswer: 'unanswered',
  medications: [],
  labsAnswer: 'unanswered',
  labs: [],
  consent: false,
};

/** Steps, in order. `fields` are the paths validated before advancing. */
export const ONBOARDING_STEPS = [
  {
    id: 'basics',
    title: 'Basic information',
    description:
      'The minimum needed to compare against age and sex criteria. Use a label instead of your name if you prefer.',
    fields: ['display_label', 'age_years', 'date_of_birth', 'sex', 'reporter'],
  },
  {
    id: 'conditions',
    title: 'Medical conditions',
    description: 'Diagnosed conditions you want compared against study criteria.',
    fields: ['conditionsAnswer', 'conditions'],
  },
  {
    id: 'history',
    title: 'Medical history',
    description: 'Relevant past events or findings.',
    fields: ['historyAnswer', 'history'],
  },
  {
    id: 'treatments',
    title: 'Previous treatments',
    description: 'Treatments and procedures you have already had.',
    fields: ['treatmentsAnswer', 'treatments'],
  },
  {
    id: 'medications',
    title: 'Current medications',
    description: 'What you are taking now.',
    fields: ['medicationsAnswer', 'medications'],
  },
  {
    id: 'labs',
    title: 'Laboratory measurements',
    description: 'Recent measurements, with their units.',
    fields: ['labsAnswer', 'labs'],
  },
  {
    id: 'location',
    title: 'Location preferences',
    description: 'Where you live or would prefer to receive care. This is optional.',
    fields: ['country', 'city', 'region'],
  },
  {
    id: 'review',
    title: 'Review and submit',
    description: 'Check what will be recorded, then confirm.',
    fields: ['consent'],
  },
] as const;

function toIsoDateTime(value: string): string {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value;
}

/**
 * Map the validated form values onto the backend create payload.
 *
 * Only populated rows produce facts, and only when the person explicitly chose
 * "I will add details" — so a skipped section never becomes a medical claim.
 */
export function buildPatientPayload(values: OnboardingValues): PatientProfileCreate {
  const facts: PatientFactCreate[] = [];

  for (const section of FACT_SECTIONS) {
    if (values[section.answer] !== 'listed') continue;
    for (const row of values[section.name] as FactRow[]) {
      const display = row.display.trim();
      if (!display) continue;

      const fact: PatientFactCreate = {
        fact_type: section.factType,
        display,
        status: (row.status || 'UNKNOWN') as FactStatus,
        source: values.reporter as FactSource,
      };
      if (section.showOnset && row.onset_date) fact.onset_date = row.onset_date;
      if (section.showValue) {
        if (row.value_numeric.trim() !== '') fact.value_numeric = Number(row.value_numeric);
        if (row.unit.trim() !== '') fact.unit = row.unit.trim();
      }
      if (section.showMeasuredAt && row.measured_at) {
        fact.measured_at = toIsoDateTime(row.measured_at);
      }
      facts.push(fact);
    }
  }

  const age = values.age_years.trim();

  return {
    display_label: values.display_label.trim() || null,
    age_years: age ? Number(age) : null,
    date_of_birth: values.date_of_birth || null,
    // "Prefer not to say" omits the value rather than guessing; the evaluator
    // then reports UNKNOWN for sex-based criteria instead of inventing a match.
    sex: values.sex === SEX_PREFER_NOT_TO_SAY ? null : values.sex || null,
    country: values.country.trim() || null,
    city: values.city.trim() || null,
    region: values.region.trim() || null,
    source: values.reporter as FactSource,
    facts,
  };
}
