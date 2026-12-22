import {
  ArrowRight,
  BadgeCheck,
  ClipboardList,
  Compass,
  FileSearch,
  ListChecks,
  Lock,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type { Metadata } from 'next';
import Link from 'next/link';

import { HeroVisual } from '@/components/brand/hero-visual';
import { SafetyDisclaimer } from '@/components/common/notices';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { SearchEntry } from '@/components/trials/search-entry';

export const metadata: Metadata = {
  title: 'Find clinical trials, discover possibilities',
  description:
    'TrialBridge helps people discover potentially relevant clinical trials through intelligent search and explainable matching against public registry data.',
};

const HOW_IT_WORKS = [
  {
    step: '1',
    icon: Search,
    title: 'Describe what you are looking for',
    description:
      'Search in your own words — a condition, a treatment, a location — and TrialBridge reads public registry records to find potentially relevant studies.',
  },
  {
    step: '2',
    icon: ClipboardList,
    title: 'Build a structured profile',
    description:
      'Add only what you choose: conditions, history, treatments and measurements. Every detail is labelled with where it came from, so gaps stay visible as gaps.',
  },
  {
    step: '3',
    icon: ListChecks,
    title: 'See an explainable comparison',
    description:
      'Each published criterion is compared and reported as MATCH, DOES_NOT_MATCH or UNKNOWN — with the exact registry wording and the evidence behind it.',
  },
  {
    step: '4',
    icon: Compass,
    title: 'Decide your next step',
    description:
      'Save studies, review locations and follow the official registry link. Final eligibility is always decided by the trial’s investigators, not by this platform.',
  },
];

const CAPABILITIES = [
  {
    icon: Sparkles,
    title: 'Keyword and semantic search',
    description:
      'Natural-language retrieval is combined with keyword matching, so a plain description can surface relevant studies even when the wording differs.',
  },
  {
    icon: FileSearch,
    title: 'Structured eligibility criteria',
    description:
      'Free-text registry criteria are parsed into comparable items while the original wording is always preserved alongside them.',
  },
  {
    icon: BadgeCheck,
    title: 'Three-state, explainable outcomes',
    description:
      'MATCH, DOES_NOT_MATCH and UNKNOWN — never a percentage, never a verdict. UNKNOWN means more information is needed, not that you qualify.',
  },
  {
    icon: Lock,
    title: 'Provenance on every detail',
    description:
      'Each piece of information records its source, so you can tell an unanswered question apart from negative medical history.',
  },
];

export default function LandingPage() {
  return (
    <>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-border bg-gradient-to-b from-primary-muted/50 via-background to-background">
        <div className="container grid items-center gap-12 py-16 lg:grid-cols-[1.05fr_0.95fr] lg:py-24">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground shadow-card">
              <ShieldCheck className="size-3.5 text-accent" aria-hidden="true" />
              Bridging patients and clinical research through intelligent discovery
            </p>
            <h1 className="mt-5 text-4xl font-semibold leading-[1.1] tracking-tight text-foreground sm:text-5xl">
              Find Clinical Trials. Discover Possibilities.
            </h1>
            <p className="mt-5 text-lg leading-relaxed text-muted-foreground">
              TrialBridge helps people discover potentially relevant clinical trials through
              intelligent search and explainable matching.
            </p>

            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild size="lg">
                <Link href="/trials">
                  Explore Clinical Trials
                  <ArrowRight aria-hidden="true" />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline">
                <Link href="/how-it-works">How It Works</Link>
              </Button>
            </div>

            <div className="mt-10">
              <SearchEntry />
            </div>
          </div>

          <HeroVisual />
        </div>
      </section>

      {/* How it works */}
      <section className="border-b border-border">
        <div className="container py-16 lg:py-20">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wide text-primary">
              How TrialBridge works
            </p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
              A clear path from a question to a considered next step
            </h2>
            <p className="mt-3 text-base leading-relaxed text-muted-foreground">
              TrialBridge never guesses. It retrieves public information, compares it transparently,
              and shows you what it knows and what it is still missing.
            </p>
          </div>

          <ol className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {HOW_IT_WORKS.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.step} className="relative">
                  <Card className="h-full">
                    <CardContent className="space-y-3 p-6">
                      <span className="flex size-10 items-center justify-center rounded-lg bg-primary-muted text-primary">
                        <Icon className="size-5" aria-hidden="true" />
                      </span>
                      <h3 className="text-base font-semibold text-foreground">{item.title}</h3>
                      <p className="text-sm leading-relaxed text-muted-foreground">
                        {item.description}
                      </p>
                    </CardContent>
                  </Card>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      {/* Capabilities */}
      <section className="border-b border-border bg-secondary/30">
        <div className="container py-16 lg:py-20">
          <div className="grid gap-12 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
            <div className="lg:sticky lg:top-24">
              <p className="text-xs font-semibold uppercase tracking-wide text-primary">
                Platform capabilities
              </p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
                Built for clarity and trust
              </h2>
              <p className="mt-3 text-base leading-relaxed text-muted-foreground">
                Discovery is only useful if you can understand why something appeared. Every part of
                TrialBridge is designed to show its reasoning rather than hide it.
              </p>
              <Button asChild variant="outline" className="mt-6">
                <Link href="/how-it-works">
                  See the full methodology
                  <ArrowRight aria-hidden="true" />
                </Link>
              </Button>
            </div>

            <ul className="grid gap-4 sm:grid-cols-2">
              {CAPABILITIES.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.title}>
                    <Card className="h-full">
                      <CardContent className="space-y-2.5 p-6">
                        <span className="flex size-9 items-center justify-center rounded-lg bg-accent-soft text-accent">
                          <Icon className="size-5" aria-hidden="true" />
                        </span>
                        <h3 className="text-base font-semibold text-foreground">{item.title}</h3>
                        <p className="text-sm leading-relaxed text-muted-foreground">
                          {item.description}
                        </p>
                      </CardContent>
                    </Card>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </section>

      {/* Discovery explanation */}
      <section className="border-b border-border">
        <div className="container py-16 lg:py-20">
          <div className="mx-auto max-w-3xl text-center">
            <p className="text-xs font-semibold uppercase tracking-wide text-primary">
              Clinical trial discovery
            </p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
              What you are actually looking at
            </h2>
            <p className="mt-4 text-base leading-relaxed text-muted-foreground">
              TrialBridge surfaces records from public clinical trial registries. A registry record
              describes a study as its sponsors reported it. It is not a live count of open places,
              and a status of “Recruiting” does not confirm that any particular hospital currently
              has an available slot.
            </p>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            <Card>
              <CardContent className="space-y-2 p-6">
                <h3 className="text-base font-semibold text-foreground">Registry recruitment status</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  Reported by the registry for the study as a whole. “Recruiting” and “Active, not
                  recruiting” are shown as clearly different states.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="space-y-2 p-6">
                <h3 className="text-base font-semibold text-foreground">Site availability</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  Whether a specific hospital is currently accepting participants. TrialBridge labels
                  this as unverified unless an authorised source has confirmed it.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="space-y-2 p-6">
                <h3 className="text-base font-semibold text-foreground">Informational comparison</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  How your information lines up with the published criteria — a starting point for a
                  conversation, not a decision about your care.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Safety & transparency */}
      <section className="bg-secondary/30">
        <div className="container py-16 lg:py-20">
          <div className="grid gap-10 lg:grid-cols-[1fr_1fr] lg:items-center">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-primary">
                Safety and transparency
              </p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
                We will never tell you that you qualify
              </h2>
              <p className="mt-4 text-base leading-relaxed text-muted-foreground">
                Only a trial’s authorised investigators can determine eligibility. TrialBridge shows
                comparisons against published criteria and always preserves the original registry
                wording, so nothing is lost in translation.
              </p>
              <ul className="mt-6 space-y-3">
                {[
                  'No percentages presented as a probability of eligibility.',
                  'No labelling of a person as clinically eligible or ineligible.',
                  'No medical advice, diagnosis or treatment recommendations.',
                  'Every trial links back to its official registry record.',
                ].map((item) => (
                  <li key={item} className="flex items-start gap-3 text-sm text-foreground">
                    <BadgeCheck className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden="true" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <Button asChild variant="outline" className="mt-7">
                <Link href="/privacy">Read our privacy &amp; safety approach</Link>
              </Button>
            </div>

            <SafetyDisclaimer />
          </div>
        </div>
      </section>
    </>
  );
}
