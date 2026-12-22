import { describe, expect, it } from 'vitest';

import {
  type OnboardingValues,
  buildPatientPayload,
  emptyFactRow,
  onboardingDefaultValues,
  onboardingSchema,
} from '@/components/patient/onboarding-schema';
import { SEX_PREFER_NOT_TO_SAY } from '@/lib/patient';

function values(overrides: Partial<OnboardingValues> = {}): OnboardingValues {
  return { ...onboardingDefaultValues, consent: true, ...overrides };
}

describe('onboardingSchema', () => {
  it('accepts a minimal profile with only consent and no facts', () => {
    const result = onboardingSchema.safeParse(values());
    expect(result.success).toBe(true);
  });

  it('requires explicit consent', () => {
    const result = onboardingSchema.safeParse(values({ consent: false }));
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues.some((issue) => issue.path[0] === 'consent')).toBe(true);
    }
  });

  it('rejects a section answered "listed" with no populated entry', () => {
    const result = onboardingSchema.safeParse(
      values({ conditionsAnswer: 'listed', conditions: [emptyFactRow()] }),
    );
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues.some((issue) => issue.path[0] === 'conditions')).toBe(true);
    }
  });

  it('does not require entries for an unanswered or "none" section', () => {
    expect(onboardingSchema.safeParse(values({ conditionsAnswer: 'none' })).success).toBe(true);
    expect(onboardingSchema.safeParse(values({ conditionsAnswer: 'unanswered' })).success).toBe(
      true,
    );
  });

  it('rejects a non-numeric laboratory value', () => {
    const result = onboardingSchema.safeParse(
      values({
        labsAnswer: 'listed',
        labs: [{ ...emptyFactRow(), display: 'HbA1c', value_numeric: 'high' }],
      }),
    );
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(
        result.error.issues.some(
          (issue) => issue.path[0] === 'labs' && issue.path[2] === 'value_numeric',
        ),
      ).toBe(true);
    }
  });

  it('rejects an impossible age', () => {
    expect(onboardingSchema.safeParse(values({ age_years: '900' })).success).toBe(false);
    expect(onboardingSchema.safeParse(values({ age_years: '40' })).success).toBe(true);
  });

  it('rejects a future date of birth', () => {
    const future = new Date(Date.now() + 86_400_000).toISOString().slice(0, 10);
    expect(onboardingSchema.safeParse(values({ date_of_birth: future })).success).toBe(false);
  });
});

describe('buildPatientPayload', () => {
  it('emits no facts when nothing is listed', () => {
    const payload = buildPatientPayload(values({ age_years: '40', sex: 'FEMALE' }));
    expect(payload.facts).toEqual([]);
    expect(payload.age_years).toBe(40);
    expect(payload.sex).toBe('FEMALE');
  });

  it('drops a section that was not answered — it never becomes a medical claim', () => {
    const payload = buildPatientPayload(
      values({ conditionsAnswer: 'none', conditions: [{ ...emptyFactRow(), display: 'ignored' }] }),
    );
    expect(payload.facts).toEqual([]);
  });

  it('builds one fact per populated entry with the reporter as the source', () => {
    const payload = buildPatientPayload(
      values({
        reporter: 'CAREGIVER_REPORTED',
        conditionsAnswer: 'listed',
        conditions: [{ ...emptyFactRow(), display: 'Type 2 diabetes', onset_date: '2019-06-01' }],
      }),
    );
    expect(payload.facts).toHaveLength(1);
    expect(payload.facts?.[0]).toMatchObject({
      fact_type: 'CONDITION',
      display: 'Type 2 diabetes',
      source: 'CAREGIVER_REPORTED',
      status: 'UNKNOWN',
      onset_date: '2019-06-01',
    });
  });

  it('only includes laboratory values and units when the section supports them', () => {
    const payload = buildPatientPayload(
      values({
        labsAnswer: 'listed',
        labs: [
          {
            ...emptyFactRow(),
            display: 'HbA1c',
            value_numeric: '7.2',
            unit: '%',
            measured_at: '2025-03-01',
          },
        ],
      }),
    );
    expect(payload.facts?.[0]).toMatchObject({
      fact_type: 'LABORATORY',
      value_numeric: 7.2,
      unit: '%',
      measured_at: '2025-03-01T00:00:00',
    });
  });

  it('omits sex entirely when the person prefers not to say', () => {
    const payload = buildPatientPayload(values({ sex: SEX_PREFER_NOT_TO_SAY }));
    expect(payload.sex).toBeNull();
  });

  it('trims empty text fields to null so a blank is never stored as a value', () => {
    const payload = buildPatientPayload(values({ display_label: '   ', country: '  ' }));
    expect(payload.display_label).toBeNull();
    expect(payload.country).toBeNull();
  });
});
