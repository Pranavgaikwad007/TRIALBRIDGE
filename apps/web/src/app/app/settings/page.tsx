import type { Metadata } from 'next';

import { SettingsView } from '@/components/app/settings-view';

export const metadata: Metadata = {
  title: 'Settings · TrialBridge',
  description: 'Connect or change the patient-data access used by your workspace.',
};

export default function SettingsPage() {
  return <SettingsView />;
}
