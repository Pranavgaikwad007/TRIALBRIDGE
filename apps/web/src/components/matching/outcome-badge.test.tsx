import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { OutcomeBadge, outcomeDescription } from '@/components/matching/outcome-badge';

describe('OutcomeBadge', () => {
  it('renders each of the three outcome labels', () => {
    render(
      <div>
        <OutcomeBadge outcome="MATCH" />
        <OutcomeBadge outcome="DOES_NOT_MATCH" />
        <OutcomeBadge outcome="UNKNOWN" />
      </div>,
    );
    expect(screen.getByText('MATCH')).toBeInTheDocument();
    expect(screen.getByText('DOES_NOT_MATCH')).toBeInTheDocument();
    expect(screen.getByText('UNKNOWN')).toBeInTheDocument();
  });

  it('describes UNKNOWN as a request for information, not a success or failure', () => {
    render(<OutcomeBadge outcome="UNKNOWN" />);
    expect(screen.getByText(/additional medical information is needed/i)).toBeInTheDocument();
    // It must not be described in "satisfied" terms.
    expect(screen.queryByText(/satisfies this published criterion/i)).toBeNull();
  });

  it('exposes a spoken description for every outcome', () => {
    expect(outcomeDescription('MATCH')).toMatch(/satisfies/i);
    expect(outcomeDescription('DOES_NOT_MATCH')).toMatch(/conflicts/i);
    expect(outcomeDescription('UNKNOWN')).toMatch(/additional medical information/i);
  });
});
