import { describe, expect, it } from 'vitest';

import {
  factTypeLabel,
  factValueLabel,
  groupFactsByType,
  profileCompleteness,
  sexLabel,
  sourceLabel,
} from '@/lib/patient';
import type { PatientFact } from '@/types/api';

function fact(overrides: Partial<PatientFact>): PatientFact {
  return {
    id: overrides.id ?? 'fact-1',
    fact_type: 'CONDITION',
    status: 'UNKNOWN',
    confidence: 'UNKNOWN',
    source: 'PATIENT_REPORTED',
    unit_normalized: null,
    recorded_at: '2025-01-01T00:00:00Z',
    ...overrides,
  };
}

describe('profileCompleteness', () => {
  it('reports every area incomplete for an empty profile', () => {
    const result = profileCompleteness({ facts: [] });
    expect(result.completed).toBe(0);
    expect(result.total).toBe(7);
    expect(result.percent).toBe(0);
  });

  it('never treats missing information as complete', () => {
    const result = profileCompleteness({ age_years: 40, sex: null, facts: [] });
    const basics = result.sections.find((section) => section.id === 'basics');
    // Age alone is not enough: sex is still missing, so basics stays incomplete.
    expect(basics?.complete).toBe(false);
  });

  it('counts supplied information', () => {
    const result = profileCompleteness({
      age_years: 40,
      sex: 'FEMALE',
      country: 'India',
      facts: [fact({ id: 'a' }), fact({ id: 'b', fact_type: 'MEDICATION' })],
    });
    expect(result.sections.find((s) => s.id === 'basics')?.complete).toBe(true);
    expect(result.sections.find((s) => s.id === 'location')?.complete).toBe(true);
    expect(result.sections.find((s) => s.id === 'conditions')?.complete).toBe(true);
    expect(result.sections.find((s) => s.id === 'medications')?.complete).toBe(true);
    expect(result.sections.find((s) => s.id === 'labs')?.complete).toBe(false);
    expect(result.percent).toBe(Math.round((4 / 7) * 100));
  });

  it('tolerates a null profile', () => {
    expect(() => profileCompleteness(null)).not.toThrow();
    expect(profileCompleteness(undefined).completed).toBe(0);
  });
});

describe('groupFactsByType', () => {
  it('groups by type in a stable medical-first order and drops empty groups', () => {
    const groups = groupFactsByType([
      fact({ id: '1', fact_type: 'LABORATORY' }),
      fact({ id: '2', fact_type: 'CONDITION' }),
      fact({ id: '3', fact_type: 'CONDITION' }),
    ]);
    expect(groups.map((group) => group.type)).toEqual(['CONDITION', 'LABORATORY']);
    expect(groups[0].facts).toHaveLength(2);
  });

  it('returns nothing for an empty list', () => {
    expect(groupFactsByType([])).toEqual([]);
  });
});

describe('label helpers', () => {
  it('labels known fact types and falls back to a humanised form', () => {
    expect(factTypeLabel('MEDICAL_HISTORY')).toBe('Medical history');
    expect(factTypeLabel('SOMETHING_NEW')).toBe('Something New');
    expect(factTypeLabel(null)).toBe('Information');
  });

  it('labels fact sources', () => {
    expect(sourceLabel('PATIENT_REPORTED')).toBe('Reported by the patient');
    expect(sourceLabel(null)).toBe('Source not stated');
  });

  it('maps sex to a label and returns null when unstated', () => {
    expect(sexLabel('FEMALE')).toBe('Female');
    expect(sexLabel('MALE')).toBe('Male');
    expect(sexLabel(null)).toBeNull();
    expect(sexLabel('')).toBeNull();
  });

  it('renders numeric values with a normalised unit when available', () => {
    expect(factValueLabel({ value_numeric: 7, unit: 'pct', unit_normalized: '%' })).toBe('7 %');
    expect(factValueLabel({ value_numeric: 12 })).toBe('12');
    expect(factValueLabel({ value_text: 'slightly elevated' })).toBe('slightly elevated');
    expect(factValueLabel({})).toBeNull();
  });
});
