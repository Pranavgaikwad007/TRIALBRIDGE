import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { PatientAccessGate } from '@/components/app/patient-access-gate';

const session = { isConnected: false, hasProfile: false };

vi.mock('next/link', () => ({
  default: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}));

vi.mock('@/lib/hooks/use-session', () => ({
  usePatientSession: () => session,
}));

function setSession(next: { isConnected: boolean; hasProfile: boolean }) {
  session.isConnected = next.isConnected;
  session.hasProfile = next.hasProfile;
}

describe('PatientAccessGate', () => {
  it('does not render patient content when no access key is connected', () => {
    setSession({ isConnected: false, hasProfile: false });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText(/patient access required/i)).toBeInTheDocument();
    expect(screen.queryByText('secret patient data')).toBeNull();
  });

  it('asks for a profile when a key is present but no profile is selected', () => {
    setSession({ isConnected: true, hasProfile: false });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText(/no profile selected/i)).toBeInTheDocument();
    expect(screen.queryByText('secret patient data')).toBeNull();
  });

  it('allows onboarding through without a profile', () => {
    setSession({ isConnected: true, hasProfile: false });
    render(
      <PatientAccessGate requireProfile={false}>
        <p>onboarding form</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText('onboarding form')).toBeInTheDocument();
  });

  it('renders the patient content once connected with a profile', () => {
    setSession({ isConnected: true, hasProfile: true });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText('secret patient data')).toBeInTheDocument();
  });
});
