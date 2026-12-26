import {
  ArrowRight,
  Database,
  FileSearch,
  GitMerge,
  ListChecks,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react';
import type { Metadata } from 'next';
import Link from 'next/link';

import { HospitalAvailabilityNotice, SafetyDisclaimer } from '@/components/common/notices';
import { PageHeader } from '@/components/common/page-header';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

export const metadata: Metadata = {
  title: 'How it works',
  description:
    'How TrialBridge discovers clinical trials, structures eligibility criteria and produces explainable, three-state comparisons.',
};

const STEPS = [
  {
    num: '01',
    icon: Database,
    title: 'Public registry records',
    body: 'TrialBridge ingests study records from public clinical trial registries and normalizes them into a consistent shape: titles, conditions, interventions, study design, eligibility text, locations and recruitment status.',
  },
  {
    num: '02',
    icon: FileSearch,
    title: 'Keyword and semantic retrieval',
    body: 'A keyword (BM25) search runs alongside a semantic vector search. The two result sets are combined with Reciprocal Rank Fusion, so a study can surface whether your wording matches its text closely or merely means something similar.',
  },
  {
    num: '03',
    icon: ListChecks,
    title: 'Structured eligibility criteria',
    body: 'Free-text eligibility criteria are parsed into comparable items — for example an age range, or a required or excluded condition. The original registry wording is stored on every item and always shown to you.',
  },
  {
    num: '04',
    icon: ShieldCheck,
    title: 'Explainable three-state comparison',
    body: 'Each criterion is compared with the information you provided and reported as MATCH, DOES_NOT_MATCH or UNKNOWN, together with the evidence that led to that result.',
  },
];

const OUTCOMES = [
  {
    label: 'MATCH',
    tone: 'text-match-foreground bg-match-soft border-match/25',
    example: 'The provided age information satisfies this trial’s age requirement.',
  },
  {
    label: 'DOES_NOT_MATCH',
    tone: 'text-conflict-foreground bg-conflict-soft border-conflict/25',
    example: 'The provided information conflicts with this published criterion.',
  },
  {
    label: 'UNKNOWN',
    tone: 'text-unknown-foreground bg-unknown-soft border-unknown/25',
    example: 'Additional medical information is needed to evaluate this criterion.',
  },
];

export default function HowItWorksPage() {
  return (
    <div className="bg-background">
      <div className="border-b border-border bg-gradient-to-b from-royal-soft/70 to-background">
        <div className="container max-w-5xl py-14 lg:py-20">
          <PageHeader
            eyebrow="How It Works"
            title="From a plain-language question to an explainable comparison"
            description={
              <p>
                TrialBridge is built around one idea: discovery is only trustworthy if you can see
                the reasoning. Here is what happens between your search and a result.
              </p>
            }
          />
        </div>
      </div>

      <div className="container max-w-5xl space-y-16 py-14 lg:py-16">
        <section className="grid gap-5 md:grid-cols-2">
          {STEPS.map((step) => {
            const Icon = step.icon;
            return (
              <Card
                key={step.num}
                className="transition-all duration-200 hover:-translate-y-0.5 hover:border-royal/25 hover:shadow-raised"
              >
                <CardContent className="space-y-3 p-7">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-royal-soft text-royal">
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="font-mono text-xs font-semibold text-slate-300">
                      {step.num}
                    </span>
                  </div>
                  <h2 className="font-serif text-xl font-medium text-royal-night">{step.title}</h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">{step.body}</p>
                </CardContent>
              </Card>
            );
          })}
        </section>

        <section className="space-y-5">
          <h2 className="font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night sm:text-3xl">
            The three outcomes, and what they mean
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            A criterion is never reduced to a percentage. There are only three honest states:
          </p>
          <div className="grid gap-5 sm:grid-cols-3">
            {OUTCOMES.map((outcome) => (
              <Card key={outcome.label} className="overflow-hidden">
                <CardContent className="space-y-3 p-6">
                  <span
                    className={`inline-flex rounded-full border px-3 py-1 font-mono text-xs font-semibold ${outcome.tone}`}
                  >
                    {outcome.label}
                  </span>
                  <p className="text-sm leading-relaxed text-muted-foreground">{outcome.example}</p>
                </CardContent>
              </Card>
            ))}
          </div>
          <p className="text-sm leading-relaxed text-muted-foreground">
            UNKNOWN is not a soft match. It means TrialBridge does not have the information it would
            need to compare the criterion — so treat it as something to discuss, not something to
            assume.
          </p>
        </section>

        <section id="sources" className="scroll-mt-24 space-y-4">
          <h2 className="flex items-center gap-2.5 font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night sm:text-3xl">
            <GitMerge className="size-6 text-royal" aria-hidden="true" />
            Data sources
          </h2>
          <div className="max-w-3xl space-y-3 text-sm leading-relaxed text-muted-foreground">
            <p>
              TrialBridge works from public clinical trial registry data. Records are attributed to
              their registry, and every study links to its official registry page so you can read
              the authoritative source directly.
            </p>
            <p>
              Registry records change over time. Each study shows when the registry last updated it
              and when TrialBridge last checked it, so you can judge whether the information is
              fresh.
            </p>
          </div>
          <HospitalAvailabilityNotice />
        </section>

        <section id="limitations" className="scroll-mt-24 space-y-4">
          <h2 className="flex items-center gap-2.5 font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night sm:text-3xl">
            <TriangleAlert className="size-6 text-unknown" aria-hidden="true" />
            Limitations
          </h2>
          <ul className="space-y-2.5 rounded-2xl border border-border bg-[#F8FAFE] p-6 text-sm leading-relaxed text-muted-foreground">
            <li>• Registry data can be incomplete, out of date, or amended after we last checked it.</li>
            <li>• A registry recruitment status is not a live count of available places at any hospital.</li>
            <li>• Eligibility criteria are written for clinicians; interpretation may vary.</li>
            <li>• A comparison is not a screening decision — investigators perform their own assessment.</li>
            <li>• TrialBridge is not a medical device and provides no medical advice.</li>
          </ul>
        </section>

        <SafetyDisclaimer />

        <div className="flex flex-wrap gap-3">
          <Button asChild variant="dark" size="lg" className="rounded-full px-7">
            <Link href="/trials">
              Explore Clinical Trials
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </Button>
          <Button asChild variant="outline" size="lg" className="rounded-full px-7">
            <Link href="/privacy">Privacy &amp; safety</Link>
          </Button>
        </div>
      </div>
    </div>
  );
}
