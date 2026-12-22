import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { VerificationBadge } from '@/components/sites/verification-badge';

describe('VerificationBadge', () => {
  it.each([
    ['UNVERIFIED', 'Unverified record'],
    ['REGISTRY_REPORTED', 'Registry-reported'],
    ['SOURCE_CONFIRMED', 'Source-confirmed'],
    ['MANUALLY_VERIFIED', 'Manually verified'],
    ['STALE', 'Verification outdated'],
  ])('renders %s distinctly as "%s"', (status, expected) => {
    render(<VerificationBadge status={status} />);
    expect(screen.getByText(expected)).toBeInTheDocument();
  });

  it('falls back to Unverified record for unknown values', () => {
    render(<VerificationBadge status={null} />);
    expect(screen.getByText('Unverified record')).toBeInTheDocument();
  });
});
