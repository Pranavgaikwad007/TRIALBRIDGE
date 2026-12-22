import type { Metadata } from 'next';

import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { DashboardView } from '@/components/patient/dashboard-view';

export const metadata: Metadata = {
  title: 'Dashboard · TrialBridge',
  description: 'Your patient workspace overview: profile completeness, recent comparisons and saved trials.',
};

export default function DashboardPage() {
  return (
    <PatientAccessGate>
      <DashboardView />
    </PatientAccessGate>
  );
}
