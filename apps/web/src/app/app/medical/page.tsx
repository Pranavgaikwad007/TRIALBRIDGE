import type { Metadata } from 'next';

import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { MedicalInfoView } from '@/components/patient/profile-view';

export const metadata: Metadata = {
  title: 'Medical information · TrialBridge',
  description: 'The medical details available for comparison against study criteria.',
};

export default function MedicalPage() {
  return (
    <PatientAccessGate>
      <MedicalInfoView />
    </PatientAccessGate>
  );
}
