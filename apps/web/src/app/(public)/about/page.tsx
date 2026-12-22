import { Compass, HeartHandshake, Scale, ShieldCheck } from 'lucide-react';
import type { Metadata } from 'next';
import Link from 'next/link';

import { SafetyDisclaimer } from '@/components/common/notices';
import { PageHeader } from '@/components/common/page-header';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

export const metadata: Metadata = {
  title: 'About TrialBridge',
  description:
    'TrialBridge is a clinical trial discovery and information-support platform. It is not a medical device and does not determine eligibility.',
};

const PRINCIPLES = [
  {
    icon: ShieldCheck,
    title: 'Information, not advice',
    description:
      'TrialBridge helps you find and understand public clinical trial information. It does not diagnose, treat, or decide whether a study is right for you.',
  },
  {
    icon: Scale,
    title: 'Explainable by default',
    description:
      'Every comparison shows its reasoning and its evidence, and always preserves the original registry wording. Nothing is hidden behind a single score.',
  },
  {
    icon: HeartHandshake,
    title: 'Respectful of uncertainty',
    description:
      'Missing information is treated as missing, never as a negative result. UNKNOWN is a request for more information, not a conclusion.',
  },
  {
    icon: Compass,
    title: 'Pointing back to the source',
    description:
      'Each study links to its official registry record, so you can always read the authoritative source for yourself.',
  },
];

export default function AboutPage() {
  return (
    <div className="container max-w-4xl space-y-14 py-14 lg:py-20">
      <PageHeader
        eyebrow="About"
        title="Bridging patients and clinical research"
        description={
          <p>
            Finding a clinical trial often means understanding dense registry records written for
            researchers, not for people. TrialBridge exists to make that information clearer — to
            help people discover potentially relevant studies and understand how their own
            information compares with published criteria.
          </p>
        }
      />

      <section className="grid gap-4 sm:grid-cols-2">
        {PRINCIPLES.map((principle) => {
          const Icon = principle.icon;
          return (
            <Card key={principle.title}>
              <CardContent className="space-y-2.5 p-6">
                <span className="flex size-9 items-center justify-center rounded-lg bg-primary-muted text-primary">
                  <Icon className="size-5" aria-hidden="true" />
                </span>
                <h2 className="text-base font-semibold text-foreground">{principle.title}</h2>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {principle.description}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-semibold tracking-tight text-foreground">What TrialBridge is not</h2>
        <div className="prose-sm max-w-none space-y-3 text-sm leading-relaxed text-muted-foreground">
          <p>
            TrialBridge is a clinical trial discovery and information-support platform. It is not a
            medical diagnosis tool, not a clinical eligibility authority, and not a medical device.
          </p>
          <p>
            Recruiting on the platform does not guarantee access to any trial, and a comparison
            shown here is not a determination of clinical eligibility. Final eligibility is always
            determined by a trial’s authorised clinical investigators during their own screening
            process.
          </p>
          <p>
            This is a development build. It is intended for demonstration with synthetic
            information only — never submit real patient information.
          </p>
        </div>
      </section>

      <SafetyDisclaimer />

      <section className="rounded-lg border border-border bg-secondary/40 p-6">
        <h2 className="text-lg font-semibold text-foreground">Explore the platform</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Start with a search, or read how discovery and matching work in detail.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <Button asChild>
            <Link href="/trials">Explore Clinical Trials</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/how-it-works">How it works</Link>
          </Button>
        </div>
      </section>
    </div>
  );
}
