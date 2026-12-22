import type { Metadata } from 'next';

import { SavedTrialsView } from '@/components/patient/saved-trials-view';

export const metadata: Metadata = {
  title: 'Saved trials · TrialBridge',
  description: 'Trials you bookmarked while exploring, kept in this browser.',
};

export default function SavedTrialsPage() {
  return <SavedTrialsView />;
}
