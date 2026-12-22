import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { FactList } from '@/components/patient/fact-list';
import type { PatientFact } from '@/types/api';

function fact(overrides: Partial<PatientFact>): PatientFact {
  return {
    id: overrides.id ?? 'fact-1',
    fact_type: 'CONDITION',
    status: 'ACTIVE',
    confidence: 'UNKNOWN',
    source: 'PATIENT_REPORTED',
    unit_normalized: null,
    recorded_at: '2025-01-01T00:00:00Z',
    ...overrides,
  };
}

describe('FactList', () => {
  it('describes an empty record without implying a negative finding', () => {
    render(<FactList facts={[]} />);
    expect(screen.getByText(/nothing has been recorded here yet/i)).toBeInTheDocument();
    // It must never read as "none" — that would imply a verified absence.
    expect(screen.queryByText(/^none$/i)).toBeNull();
  });

  it('groups facts and shows each entry with its source', () => {
    render(
      <FactList
        facts={[
          fact({ id: '1', display: 'Type 2 diabetes', fact_type: 'CONDITION' }),
          fact({ id: '2', display: 'Metformin', fact_type: 'MEDICATION', source: 'CLINICIAN_RECORD' }),
        ]}
      />,
    );

    expect(screen.getByText('Type 2 diabetes')).toBeInTheDocument();
    expect(screen.getByText('Metformin')).toBeInTheDocument();
    expect(screen.getByText('Condition')).toBeInTheDocument();
    expect(screen.getByText('Medication')).toBeInTheDocument();
    expect(screen.getByText('Reported by the patient')).toBeInTheDocument();
    expect(screen.getByText('From a clinician record')).toBeInTheDocument();
  });

  it('renders a numeric laboratory value with its unit', () => {
    render(
      <FactList
        facts={[
          fact({
            id: '3',
            fact_type: 'LABORATORY',
            display: 'HbA1c',
            value_numeric: 7.2,
            unit: '%',
            unit_normalized: '%',
          }),
        ]}
      />,
    );
    expect(screen.getByText(/7\.2 %/)).toBeInTheDocument();
  });
});
