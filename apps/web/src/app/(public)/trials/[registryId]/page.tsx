import type { Metadata } from 'next';

import { TrialDetailView } from '@/components/trials/trial-detail-view';

interface TrialDetailPageProps {
  params: Promise<{ registryId: string }>;
  searchParams: Promise<{ source?: string }>;
}

export async function generateMetadata({ params }: TrialDetailPageProps): Promise<Metadata> {
  const { registryId } = await params;
  return {
    title: `Trial ${registryId}`,
    description:
      'Full clinical trial information: study design, eligibility criteria in the original registry wording, locations, recruitment status and the official registry source.',
  };
}

export default async function TrialDetailPage({ params, searchParams }: TrialDetailPageProps) {
  const { registryId } = await params;
  const { source } = await searchParams;

  return (
    <div className="container max-w-5xl py-10 lg:py-14">
      <TrialDetailView registryId={registryId} registrySource={source || undefined} />
    </div>
  );
}
