import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { PatientAccessGate } from '@/components/app/patient-access-gate';

const session = { isConnected: false, hasProfile: false };
const auth = { isAuthenticated: false, isLoading: false, user: null };

vi.mock('next/link', () => ({
  default: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}));

vi.mock('@/lib/hooks/use-session', () => ({
  usePatientSession: () => session,
}));

vi.mock('@/lib/hooks/use-auth', () => ({
  useAuth: () => auth,
}));

function setState(next: {
  isConnected?: boolean;
  hasProfile?: boolean;
  isAuthenticated?: boolean;
  isLoading?: boolean;
}) {
  session.isConnected = next.isConnected ?? false;
  session.hasProfile = next.hasProfile ?? false;
  auth.isAuthenticated = next.isAuthenticated ?? false;
  auth.isLoading = next.isLoading ?? false;
}

describe('PatientAccessGate', () => {
  it('does not render patient content when neither signed in nor using an API key', () => {
    setState({});
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText(/sign in required/i)).toBeInTheDocument();
    expect(screen.queryByText('secret patient data')).toBeNull();
  });

  it('asks for a profile when authenticated via JWT cookie but no profile is selected', () => {
    setState({ isAuthenticated: true, hasProfile: false });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText(/no profile selected/i)).toBeInTheDocument();
    expect(screen.queryByText('secret patient data')).toBeNull();
  });

  it('allows authenticated JWT users to access onboarding without an API key', () => {
    setState({ isAuthenticated: true, hasProfile: false });
    render(
      <PatientAccessGate requireProfile={false}>
        <p>onboarding form</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText('onboarding form')).toBeInTheDocument();
  });

  it('renders patient content for authenticated JWT users with an active profile', () => {
    setState({ isAuthenticated: true, hasProfile: true });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText('secret patient data')).toBeInTheDocument();
  });

  it('continues supporting legacy API-key access when a profile is selected', () => {
    setState({ isConnected: true, hasProfile: true });
    render(
      <PatientAccessGate>
        <p>secret patient data</p>
      </PatientAccessGate>,
    );
    expect(screen.getByText('secret patient data')).toBeInTheDocument();
  });
});
