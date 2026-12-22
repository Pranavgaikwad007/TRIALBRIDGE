import {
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
    icon: Database,
    title: '1. Public registry records',
    body: 'TrialBridge ingests study records from public clinical trial registries and normalizes them into a consistent shape: titles, conditions, interventions, study design, eligibility text, locations and recruitment status.',
  },
  {
    icon: FileSearch,
    title: '2. Keyword and semantic retrieval',
    body: 'A keyword (BM25) search runs alongside a semantic vector search. The two result sets are combined with Reciprocal Rank Fusion, so a study can surface whether your wording matches its text closely or merely means something similar.',
  },
  {
    icon: ListChecks,
    title: '3. Structured eligibility criteria',
    body: 'Free-text eligibility criteria are parsed into comparable items — for example an age range, or a required or excluded condition. The original registry wording is stored on every item and always shown to you.',
  },
  {
    icon: ShieldCheck,
    title: '4. Explainable three-state comparison',
    body: 'Each criterion is compared with the information you provided and reported as MATCH, DOES_NOT_MATCH or UNKNOWN, together with the evidence that led to that result.',
  },
];

const OUTCOMES = [
  {
    label: 'MATCH',
    tone: 'text-match',
    example: 'The provided age information satisfies this trial’s age requirement.',
  },
  {
    label: 'DOES_NOT_MATCH',
    tone: 'text-conflict',
    example: 'The provided information conflicts with this published criterion.',
  },
  {
    label: 'UNKNOWN',
    tone: 'text-unknown',
    example: 'Additional medical information is needed to evaluate this criterion.',
  },
];

export default function HowItWorksPage() {
  return (
    <div className="container max-w-4xl space-y-14 py-14 lg:py-20">
      <PageHeader
        eyebrow="How it works"
        title="From a plain-language question to an explainable comparison"
        description={
          <p>
            TrialBridge is built around one idea: discovery is only trustworthy if you can see the
            reasoning. Here is what happens between your search and a result.
          </p>
        }
      />

      <section className="space-y-4">
        {STEPS.map((step) => {
          const Icon = step.icon;
          return (
            <div
              key={step.title}
              className="flex gap-4 rounded-lg border border-border bg-card p-5 shadow-card"
            >
              <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-muted text-primary">
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-foreground">{step.title}</h2>
                <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{step.body}</p>
              </div>
            </div>
          );
        })}
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-semibold tracking-tight text-foreground">
          The three outcomes, and what they mean
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          A criterion is never reduced to a percentage. There are only three honest states:
        </p>
        <div className="grid gap-4 sm:grid-cols-3">
          {OUTCOMES.map((outcome) => (
            <Card key={outcome.label}>
              <CardContent className="space-y-2 p-5">
                <p className={`font-mono text-sm font-semibold ${outcome.tone}`}>{outcome.label}</p>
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
        <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
          <GitMerge className="size-6 text-primary" aria-hidden="true" />
          Data sources
        </h2>
        <div className="space-y-3 text-sm leading-relaxed text-muted-foreground">
          <p>
            TrialBridge works from public clinical trial registry data. Records are attributed to
            their registry, and every study links to its official registry page so you can read the
            authoritative source directly.
          </p>
          <p>
            Registry records change over time. Each study shows when the registry last updated it and
            when TrialBridge last checked it, so you can judge whether the information is fresh.
          </p>
        </div>
        <HospitalAvailabilityNotice />
      </section>

      <section id="limitations" className="scroll-mt-24 space-y-4">
        <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
          <TriangleAlert className="size-6 text-unknown" aria-hidden="true" />
          Limitations
        </h2>
        <ul className="space-y-2 text-sm leading-relaxed text-muted-foreground">
          <li>• Registry data can be incomplete, out of date, or amended after we last checked it.</li>
          <li>• A registry recruitment status is not a live count of available places at any hospital.</li>
          <li>• Eligibility criteria are written for clinicians; interpretation may vary.</li>
          <li>• A comparison is not a screening decision — investigators perform their own assessment.</li>
          <li>• TrialBridge is not a medical device and provides no medical advice.</li>
        </ul>
      </section>

      <SafetyDisclaimer />

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link href="/trials">Explore Clinical Trials</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/privacy">Privacy &amp; safety</Link>
        </Button>
      </div>
    </div>
  );
}
