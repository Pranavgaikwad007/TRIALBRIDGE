import { ArrowRight, Compass, HeartHandshake, Mail, Scale, ShieldCheck } from 'lucide-react';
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
    <div className="bg-background">
      <div className="border-b border-border bg-gradient-to-b from-royal-soft/70 to-background">
        <div className="container max-w-5xl py-14 lg:py-20">
          <PageHeader
            eyebrow="About Us"
            title="Bridging patients and clinical research"
            description={
              <p>
                Finding a clinical trial often means understanding dense registry records written for
                researchers, not for people. TrialBridge exists to make that information clearer —
                to help people discover potentially relevant studies and understand how their own
                information compares with published criteria.
              </p>
            }
          />
        </div>
      </div>

      <div className="container max-w-5xl space-y-14 py-14 lg:py-16">
        <section className="grid gap-5 sm:grid-cols-2">
          {PRINCIPLES.map((principle) => {
            const Icon = principle.icon;
            return (
              <Card
                key={principle.title}
                className="transition-all duration-200 hover:-translate-y-0.5 hover:border-royal/25 hover:shadow-raised"
              >
                <CardContent className="space-y-3 p-7">
                  <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-royal-soft text-royal">
                    <Icon className="size-5" aria-hidden="true" />
                  </span>
                  <h2 className="font-serif text-xl font-medium text-royal-night">
                    {principle.title}
                  </h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {principle.description}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </section>

        <section className="space-y-4">
          <h2 className="font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night sm:text-3xl">
            What TrialBridge is not
          </h2>
          <div className="max-w-3xl space-y-3 text-sm leading-relaxed text-muted-foreground sm:text-[15px]">
            <p>
              TrialBridge is a clinical trial discovery and information-support platform. It is not
              a medical diagnosis tool, not a clinical eligibility authority, and not a medical
              device.
            </p>
            <p>
              Recruiting on the platform does not guarantee access to any trial, and a comparison
              shown here is not a determination of clinical eligibility. Final eligibility is always
              determined by a trial&apos;s authorised clinical investigators during their own
              screening process.
            </p>
            <p>
              This is a development build. It is intended for demonstration with synthetic
              information only — never submit real patient information.
            </p>
          </div>
        </section>

        <SafetyDisclaimer />

        <section
          id="contact"
          className="scroll-mt-24 rounded-3xl border border-royal/15 bg-royal-soft/60 p-8 sm:p-10"
        >
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="max-w-xl space-y-2">
              <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.1em] text-royal">
                <Mail className="size-3.5" aria-hidden="true" />
                Contact &amp; Feedback
              </p>
              <h2 className="font-serif text-2xl font-medium text-royal-night sm:text-3xl">
                Questions about a trial record or the platform?
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground">
                For specific study eligibility or enrollment availability, always contact the
                official research site listed on the registry record. For platform questions or
                feedback, use the project&apos;s official GitHub repository.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-3">
              <Button asChild variant="dark" className="rounded-full px-6">
                <a
                  href="https://github.com/Pranavgaikwad007/TRIALBRIDGE/issues"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open an Issue
                  <ArrowRight className="size-4" aria-hidden="true" />
                </a>
              </Button>
              <Button asChild variant="outline" className="rounded-full px-6">
                <Link href="/trials">Explore Trials</Link>
              </Button>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
