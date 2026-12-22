import type { Metadata } from 'next';

import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { ProfileView } from '@/components/patient/profile-view';

export const metadata: Metadata = {
  title: 'Patient profile · TrialBridge',
  description: 'The information you have chosen to share, grouped by type.',
};

export default function ProfilePage() {
  return (
    <PatientAccessGate>
      <ProfileView />
    </PatientAccessGate>
  );
}
