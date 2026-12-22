import type { Metadata } from 'next';

import { PageHeader } from '@/components/common/page-header';
import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { MatchWorkbench } from '@/components/matching/match-workbench';

export const metadata: Metadata = {
  title: 'Matching results · TrialBridge',
  description:
    'Compare your recorded profile against the published eligibility criteria of relevant clinical trials.',
};

export default function MatchesPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <PageHeader
        eyebrow="Patient workspace"
        title="Matching results"
        description="Compare what you have recorded against the inclusion and exclusion criteria published for candidate studies. Results are informational only."
      />
      <PatientAccessGate>
        <MatchWorkbench />
      </PatientAccessGate>
    </div>
  );
}
