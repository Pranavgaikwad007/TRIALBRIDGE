import type { Metadata } from 'next';
import { Suspense } from 'react';

import { HospitalAvailabilityNotice } from '@/components/common/notices';
import { PageHeader } from '@/components/common/page-header';
import { ResultListSkeleton } from '@/components/common/query-state';
import { CentresDiscoveryView } from '@/components/sites/centres-discovery-view';

export const metadata: Metadata = {
  title: 'Research centres',
  description:
    'Discover clinical research centres on an interactive map, filter by location, distance, verification status and trial phase.',
};

export default function CentresPage() {
  return (
    <div className="container space-y-8 py-10 lg:py-14">
      <PageHeader
        eyebrow="Geolocation & site discovery"
        title="Clinical Research Centres"
        description={
          <p>
            Explore public registry-listed research centres by city, country or optional distance.
            Verification status reflects the source record, not confirmed participant slots.
          </p>
        }
      />
      <HospitalAvailabilityNotice />
      <Suspense fallback={<ResultListSkeleton />}>
        <CentresDiscoveryView />
      </Suspense>
    </div>
  );
}
