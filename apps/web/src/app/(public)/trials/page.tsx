import type { Metadata } from 'next';
import { Suspense } from 'react';

import { HospitalAvailabilityNotice } from '@/components/common/notices';
import { PageHeader } from '@/components/common/page-header';
import { ResultListSkeleton } from '@/components/common/query-state';
import { DiscoveryView } from '@/components/trials/discovery-view';

export const metadata: Metadata = {
  title: 'Clinical trial discovery',
  description:
    'Search public clinical trial registries with keyword and semantic search, filter by recruitment status, phase, country and condition.',
};

export default function TrialsPage() {
  return (
    <div className="container space-y-8 py-10 lg:py-14">
      <div className="space-y-4">
        <PageHeader
          eyebrow="Clinical trial discovery"
          title="Explore Clinical Trials"
          description={
            <p>
              Search public registry records in your own words. Results show the registry recruitment
              status, study phase, location and when the record was last updated.
            </p>
          }
        />
        <HospitalAvailabilityNotice variant="compact" />
      </div>
      <Suspense fallback={<ResultListSkeleton />}>
        <DiscoveryView />
      </Suspense>
    </div>
  );
}
