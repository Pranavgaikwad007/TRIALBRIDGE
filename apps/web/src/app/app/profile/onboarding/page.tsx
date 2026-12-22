'use client';

import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { OnboardingForm } from '@/components/patient/onboarding-form';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Onboarding sits behind the key gate but deliberately *not* behind the
 * profile gate — building a profile is how you get one. The form is told
 * whether a profile is already selected so it can warn that saving creates a
 * new profile version (the backend has no update endpoint).
 */
export default function OnboardingPage() {
  const { hasProfile } = usePatientSession();

  return (
    <PatientAccessGate requireProfile={false}>
      <OnboardingForm hasExistingProfile={hasProfile} />
    </PatientAccessGate>
  );
}
