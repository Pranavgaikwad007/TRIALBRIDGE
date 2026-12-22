import type { Metadata } from 'next';

import { CentreDetailView } from '@/components/sites/centre-detail-view';

export const metadata: Metadata = {
  title: 'Research centre details',
  description:
    'View research centre location, verification status, public contact information and associated clinical trials.',
};

export default async function CentreDetailPage({
  params,
}: {
  params: Promise<{ siteId: string }>;
}) {
  const { siteId } = await params;
  return (
    <div className="container py-10 lg:py-14">
      <CentreDetailView siteId={decodeURIComponent(siteId)} />
    </div>
  );
}
