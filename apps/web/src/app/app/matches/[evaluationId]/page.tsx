import type { Metadata } from 'next';

import { PatientAccessGate } from '@/components/app/patient-access-gate';
import { MatchEvaluationView } from '@/components/matching/match-evaluation-view';

export const metadata: Metadata = {
  title: 'Stored comparison · TrialBridge',
  description: 'Criterion-level evaluation of a stored trial comparison.',
};

interface MatchEvaluationPageProps {
  params: Promise<{ evaluationId: string }>;
}

export default async function MatchEvaluationPage({ params }: MatchEvaluationPageProps) {
  const { evaluationId } = await params;

  return (
    <PatientAccessGate>
      <MatchEvaluationView evaluationId={evaluationId} />
    </PatientAccessGate>
  );
}
