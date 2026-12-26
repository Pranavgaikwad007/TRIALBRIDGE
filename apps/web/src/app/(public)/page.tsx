import {
  ArrowRight,
  BadgeCheck,
  CheckCircle2,
  ClipboardList,
  Compass,
  Database,
  Eye,
  FileSearch,
  Globe2,
  HelpCircle,
  ListChecks,
  Lock,
  MapPin,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
  UserCheck,
  XCircle,
} from 'lucide-react';
import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';

import { HeroVisual } from '@/components/brand/hero-visual';
import { SafetyDisclaimer } from '@/components/common/notices';
import { SearchEntry } from '@/components/trials/search-entry';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

export const metadata: Metadata = {
  title: 'Discover Clinical Trials. Find Your Possibilities.',
  description:
    'An AI-powered platform that helps patients discover potentially relevant clinical trials through intelligent search and explainable eligibility matching.',
};

const CORE_PILLARS = [
  {
    icon: Search,
    title: 'Discover Clinical Trials',
    description:
      'Search across structured public clinical trial registries using plain-language conditions, treatments, phases, and keywords.',
    points: ['Keyword (BM25) + semantic search', 'Official registry source links'],
    href: '/trials',
    cta: 'Explore trials',
    featured: false,
  },
  {
    icon: Sparkles,
    title: 'AI-Powered Eligibility Matching',
    description:
      'Compare structured medical facts against published inclusion and exclusion criteria with clear, explainable three-state reasoning.',
    points: ['MATCH, DOES NOT MATCH & UNKNOWN', 'Original registry text preserved'],
    href: '/app/matches',
    cta: 'View matching',
    featured: true,
  },
  {
    icon: MapPin,
    title: 'Location-Aware Trial Discovery',
    description:
      'Explore research sites and trial locations geographically while clearly separating registry status from unverified hospital slots.',
    points: ['Map & distance-based discovery', 'Honest site-verification labels'],
    href: '/centres',
    cta: 'Find centres',
    featured: false,
  },
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    icon: ClipboardList,
    title: 'Patient Medical Profile',
    description: 'Add only the conditions, history, and measurements you choose.',
  },
  {
    step: '02',
    icon: Database,
    title: 'Trial Data Discovery',
    description: 'Retrieve normalized records from public clinical trial registries.',
  },
  {
    step: '03',
    icon: Sparkles,
    title: 'AI Eligibility Matching',
    description: 'Compare structured facts against published criteria transparently.',
  },
  {
    step: '04',
    icon: ListChecks,
    title: 'Relevant Trial Results',
    description: 'Review MATCH, conflict, and UNKNOWN states with exact wording.',
  },
  {
    step: '05',
    icon: UserCheck,
    title: 'Investigator Verification',
    description: 'Confirm eligibility and open slots directly with the trial team.',
  },
];

const WHY_TRIALBRIDGE = [
  {
    icon: Compass,
    title: 'Simplified trial discovery',
    description:
      'Navigate clinical research in plain language instead of deciphering dense, fragmented registry databases.',
  },
  {
    icon: FileSearch,
    title: 'Easier understanding of eligibility',
    description:
      'Published inclusion and exclusion criteria are broken down into readable items while preserving original text.',
  },
  {
    icon: Globe2,
    title: 'Better access to research information',
    description:
      'Find international and India-located studies, view study phases, and explore research centre locations.',
  },
  {
    icon: Eye,
    title: 'More transparent trial information',
    description:
      'Every record displays provenance, update dates, and honest status labels with direct official registry links.',
  },
];

const TRUST_STRIP = [
  'ClinicalTrials.gov API v2',
  'BM25 + Semantic Retrieval',
  '3-State Explainable Matching',
  'Location-Aware Discovery',
  'Source Provenance Built In',
];

export default function LandingPage() {
  return (
    <>
      {/* =====================================================================
          HERO — Royal Blue Sky + Centered Serif + Floating Workspace + Meadow
         ===================================================================== */}
      <section className="relative overflow-hidden bg-[#1A4AE2] pt-[72px]">
        {/* Seamless top-to-bottom royal blue gradient */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#153ECA] via-[#1A4AE2] to-[#2358EE]"
        />
        {/* Subtle radial sky glow behind headline */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute left-1/2 top-16 h-[28rem] w-[58rem] -translate-x-1/2 rounded-full bg-sky-300/15 blur-3xl"
        />
        {/* Photorealistic rolling green meadow anchored seamlessly across the lower hero */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-[440px] sm:h-[520px] lg:h-[600px]"
        >
          <Image
            src="/images/hero-meadow.jpg"
            alt=""
            fill
            priority
            sizes="100vw"
            className="object-cover object-bottom"
          />
          {/* Feather top edge smoothly into the solid royal blue hero sky */}
          <div className="absolute inset-x-0 top-0 h-44 bg-gradient-to-b from-[#1D4EE4] via-[#1D4EE4]/60 to-transparent" />
          {/* Gentle dark-green grounding veil at bottom for crisp glass strip legibility */}
          <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-[#163413]/55 to-transparent" />
        </div>

        <div className="container relative z-10 flex flex-col items-center pt-14 text-center sm:pt-20 lg:pt-24">
          {/* Trust / technology badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-4 py-1.5 text-xs font-medium text-white backdrop-blur-md">
            <span className="flex size-5 items-center justify-center rounded-full bg-white text-royal">
              <ShieldCheck className="size-3" aria-hidden="true" />
            </span>
            <span>AI-Powered Clinical Trial Discovery</span>
          </div>

          {/* Centered editorial serif headline */}
          <h1 className="mt-6 max-w-4xl font-serif text-[2.75rem] font-normal leading-[1.06] tracking-[-0.025em] text-white sm:text-6xl lg:text-[4.5rem]">
            Discover Clinical Trials.
            <br />
            <span className="italic text-sky-100">Find Your Possibilities.</span>
          </h1>

          {/* Supporting copy */}
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-white/85 sm:text-lg">
            An AI-powered platform that helps patients discover potentially relevant clinical trials
            through intelligent search and explainable eligibility matching.
          </p>

          {/* Primary & secondary CTAs */}
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Button
              asChild
              size="lg"
              className="h-12 rounded-full bg-royal-night px-7 text-sm font-medium text-white shadow-raised transition-transform hover:-translate-y-0.5 hover:bg-royal-night/95"
            >
              <Link href="/trials">
                Explore Clinical Trials
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </Button>
            <Button
              asChild
              size="lg"
              variant="outline"
              className="h-12 rounded-full border-white/30 bg-white/10 px-7 text-sm font-medium text-white backdrop-blur-md hover:bg-white/20 hover:text-white"
            >
              <Link href="/how-it-works">
                <Play className="size-3.5 fill-current" aria-hidden="true" />
                How It Works
              </Link>
            </Button>
          </div>

          {/* Floating workspace preview rising out of the rolling green hills */}
          <div className="mt-14 w-full sm:mt-16">
            <HeroVisual />
          </div>

          {/* Translucent architecture ribbon resting across the meadow base */}
          <div className="mt-10 flex w-full flex-wrap items-center justify-center gap-x-8 gap-y-3 pb-10 pt-2 sm:mt-12 sm:pb-12">
            {TRUST_STRIP.map((item) => (
              <span
                key={item}
                className="inline-flex items-center gap-2 text-xs font-medium tracking-wide text-white/95 drop-shadow-sm sm:text-[13px]"
              >
                <span className="size-1.5 rounded-full bg-emerald-300" aria-hidden="true" />
                {item}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION A — What TrialBridge Does (Ref 2 editorial white + obsidian center card)
         ===================================================================== */}
      <section className="border-b border-border bg-white py-20 lg:py-28">
        <div className="container">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-secondary/60 px-3.5 py-1 text-xs font-medium text-muted-foreground">
              <span className="size-2 rounded-full bg-royal-night" aria-hidden="true" />
              What TrialBridge Does
            </span>
            <h2 className="mt-5 font-serif text-3xl font-normal tracking-[-0.02em] text-royal-night sm:text-5xl">
              Bridging Patients and{' '}
              <span className="text-slate-400">Clinical Research</span>
            </h2>
            <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-muted-foreground">
              TrialBridge simplifies clinical trial discovery by bringing public trial information
              together and helping users understand potentially relevant eligibility criteria —
              clearly, honestly, and with full source attribution.
            </p>
          </div>

          <div className="mt-14 grid gap-6 lg:grid-cols-3 lg:items-stretch">
            {CORE_PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <div
                  key={pillar.title}
                  className={
                    pillar.featured
                      ? 'group flex flex-col justify-between rounded-3xl bg-royal-night p-8 text-white shadow-overlay transition-transform duration-300 hover:-translate-y-1'
                      : 'group flex flex-col justify-between rounded-3xl border border-border bg-white p-8 shadow-card transition-all duration-300 hover:-translate-y-1 hover:border-royal/25 hover:shadow-raised'
                  }
                >
                  <div>
                    <span
                      className={
                        pillar.featured
                          ? 'inline-flex size-12 items-center justify-center rounded-2xl bg-white text-royal-night'
                          : 'inline-flex size-12 items-center justify-center rounded-2xl bg-royal-night text-white'
                      }
                    >
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <h3
                      className={
                        pillar.featured
                          ? 'mt-7 font-serif text-2xl font-medium tracking-[-0.015em] text-white'
                          : 'mt-7 font-serif text-2xl font-medium tracking-[-0.015em] text-royal-night'
                      }
                    >
                      {pillar.title}
                    </h3>
                    <p
                      className={
                        pillar.featured
                          ? 'mt-3 text-sm leading-relaxed text-slate-300'
                          : 'mt-3 text-sm leading-relaxed text-muted-foreground'
                      }
                    >
                      {pillar.description}
                    </p>
                    <ul className="mt-6 space-y-2.5">
                      {pillar.points.map((point) => (
                        <li
                          key={point}
                          className={
                            pillar.featured
                              ? 'flex items-center gap-2.5 text-xs font-medium text-sky-100'
                              : 'flex items-center gap-2.5 text-xs font-medium text-foreground'
                          }
                        >
                          <Sparkles
                            className={
                              pillar.featured
                                ? 'size-3.5 shrink-0 text-turquoise'
                                : 'size-3.5 shrink-0 text-royal'
                            }
                            aria-hidden="true"
                          />
                          <span>{point}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div
                    className={
                      pillar.featured
                        ? 'mt-8 border-t border-white/15 pt-5'
                        : 'mt-8 border-t border-border pt-5'
                    }
                  >
                    <Link
                      href={pillar.href}
                      className={
                        pillar.featured
                          ? 'inline-flex items-center gap-2 text-sm font-medium text-white transition-colors hover:text-sky-200'
                          : 'inline-flex items-center gap-2 text-sm font-medium text-royal-night transition-colors hover:text-royal'
                      }
                    >
                      {pillar.cta}
                      <ArrowRight
                        className="size-4 transition-transform group-hover:translate-x-1"
                        aria-hidden="true"
                      />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION B — How It Works (Connected 5-step clinical workflow)
         ===================================================================== */}
      <section className="border-b border-border bg-[#F7F9FE] py-20 lg:py-28">
        <div className="container">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-white px-3.5 py-1 text-xs font-medium text-muted-foreground shadow-sm">
              <span className="size-2 rounded-full bg-turquoise" aria-hidden="true" />
              How It Works
            </span>
            <h2 className="mt-5 font-serif text-3xl font-normal tracking-[-0.02em] text-royal-night sm:text-5xl">
              From Patient Profile to{' '}
              <span className="text-slate-400">Potential Trial Matches</span>
            </h2>
            <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-muted-foreground">
              A transparent, step-by-step workflow where every comparison stays anchored to public
              registry wording and final decisions remain with clinical investigators.
            </p>
          </div>

          <div className="relative mt-16">
            {/* Subtle connecting horizontal line on desktop */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute left-[10%] right-[10%] top-12 hidden h-px bg-gradient-to-r from-royal/15 via-turquoise/50 to-royal/15 lg:block"
            />
            <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-5">
              {WORKFLOW_STEPS.map((item) => {
                const Icon = item.icon;
                return (
                  <li
                    key={item.step}
                    className="group relative flex flex-col rounded-2xl border border-border bg-white p-6 shadow-card transition-all duration-300 hover:-translate-y-1 hover:border-royal/30 hover:shadow-raised"
                  >
                    <div className="flex items-center justify-between">
                      <span className="relative z-10 inline-flex size-12 items-center justify-center rounded-2xl bg-royal-soft text-royal ring-4 ring-white transition-colors group-hover:bg-royal group-hover:text-white">
                        <Icon className="size-5" aria-hidden="true" />
                      </span>
                      <span className="font-mono text-xs font-semibold text-slate-300">
                        {item.step}
                      </span>
                    </div>
                    <h3 className="mt-5 text-[15px] font-semibold leading-snug text-royal-night">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                      {item.description}
                    </p>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION C — Platform Features (Ref 1 Royal Blue + Meadow Bento Cards)
         ===================================================================== */}
      <section className="border-b border-border bg-white py-20 lg:py-28">
        <div className="container">
          <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
            <div className="max-w-2xl">
              <span className="inline-flex items-center gap-2 rounded-full bg-royal-night px-3.5 py-1 text-xs font-medium text-white">
                <Sparkles className="size-3 text-turquoise" aria-hidden="true" />
                Platform Features
              </span>
              <h2 className="mt-5 font-serif text-3xl font-normal leading-[1.1] tracking-[-0.02em] text-royal-night sm:text-5xl">
                Everything You Need to Explore Clinical Research
              </h2>
            </div>
            <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
              Built to coordinate public registry discovery, condition search, and explainable
              criteria comparison with clarity and control.
            </p>
          </div>

          {/* 2-column dramatic Royal Blue + Meadow editorial cards (Ref 1 style) */}
          <div className="mt-12 grid gap-6 lg:grid-cols-2">
            {/* Card 1: Intelligent Search & Condition Discovery */}
            <div className="group relative min-h-[360px] overflow-hidden rounded-3xl bg-[#10329E] p-8 text-white shadow-raised sm:p-10">
              <Image
                src="/images/feature-meadow.jpg"
                alt=""
                fill
                sizes="(max-width: 1024px) 100vw, 50vw"
                className="object-cover object-bottom opacity-85 transition-transform duration-700 group-hover:scale-[1.03]"
              />
              <div
                aria-hidden="true"
                className="absolute inset-0 bg-gradient-to-b from-[#0E2C90]/95 via-[#133AB0]/80 to-[#142F13]/75"
              />
              {/* Subtle geometric arcs */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -right-16 -top-16 size-64 rounded-full border border-white/15"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -left-20 top-12 size-48 rounded-full border border-white/10"
              />

              <div className="relative z-10 flex h-full flex-col justify-between gap-10">
                {/* Floating node graphic */}
                <div aria-hidden="true" className="mx-auto flex items-center gap-3 pt-4">
                  <div className="rounded-xl border border-white/25 bg-[#0A1D66]/80 px-4 py-3 text-xs backdrop-blur-md">
                    <p className="font-semibold text-white">Condition Query</p>
                    <p className="mt-0.5 text-[11px] text-sky-200">BM25 + Semantic</p>
                  </div>
                  <div className="h-px w-8 bg-white/40" />
                  <div className="rounded-xl border border-white/30 bg-white px-4 py-3 text-xs text-royal-night shadow-lg">
                    <p className="font-semibold">Normalized Trials</p>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">With source links</p>
                  </div>
                </div>

                <div className="space-y-3 text-center">
                  <h3 className="font-serif text-2xl font-medium sm:text-3xl">
                    Search Across Clinical Trials
                  </h3>
                  <p className="mx-auto max-w-md text-sm leading-relaxed text-white/85">
                    Search by medical condition, keyword, or natural-language description while
                    viewing transparent trial details, phases, and original registry sources.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2 pt-2">
                    <span className="rounded-full bg-white/15 px-3 py-1 text-[11px] font-medium backdrop-blur-sm">
                      Medical condition search
                    </span>
                    <span className="rounded-full bg-white/15 px-3 py-1 text-[11px] font-medium backdrop-blur-sm">
                      Transparent source info
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Card 2: AI-Assisted Eligibility Interpretation */}
            <div className="group relative min-h-[360px] overflow-hidden rounded-3xl bg-[#0F2F99] p-8 text-white shadow-raised sm:p-10">
              <Image
                src="/images/feature-meadow.jpg"
                alt=""
                fill
                sizes="(max-width: 1024px) 100vw, 50vw"
                className="object-cover object-bottom opacity-85 transition-transform duration-700 group-hover:scale-[1.03]"
              />
              <div
                aria-hidden="true"
                className="absolute inset-0 bg-gradient-to-b from-[#0C267A]/95 via-[#133AB0]/80 to-[#142F13]/75"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -left-16 -top-12 size-60 rounded-full border border-white/15"
              />

              <div className="relative z-10 flex h-full flex-col justify-between gap-10">
                {/* Floating 3-state pills */}
                <div aria-hidden="true" className="mx-auto grid w-full max-w-sm gap-2 pt-2">
                  <div className="flex items-center justify-between rounded-xl border border-white/25 bg-[#0A1D66]/80 px-4 py-2.5 text-xs backdrop-blur-md">
                    <span className="inline-flex items-center gap-2 font-medium">
                      <CheckCircle2 className="size-3.5 text-emerald-300" />
                      MATCH
                    </span>
                    <span className="text-[11px] text-white/75">Evidence satisfied</span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/25 bg-[#0A1D66]/80 px-4 py-2.5 text-xs backdrop-blur-md">
                    <span className="inline-flex items-center gap-2 font-medium">
                      <HelpCircle className="size-3.5 text-amber-300" />
                      UNKNOWN
                    </span>
                    <span className="text-[11px] text-white/75">Additional info needed</span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/25 bg-[#0A1D66]/80 px-4 py-2.5 text-xs backdrop-blur-md">
                    <span className="inline-flex items-center gap-2 font-medium">
                      <XCircle className="size-3.5 text-rose-300" />
                      DOES NOT MATCH
                    </span>
                    <span className="text-[11px] text-white/75">Conflicts with criterion</span>
                  </div>
                </div>

                <div className="space-y-3 text-center">
                  <h3 className="font-serif text-2xl font-medium sm:text-3xl">
                    AI-Assisted Eligibility Review
                  </h3>
                  <p className="mx-auto max-w-md text-sm leading-relaxed text-white/85">
                    Every criterion is classified transparently as Match, Mismatch, or Unknown —
                    never reduced to an opaque score or presented as a clinical verdict.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2 pt-2">
                    <span className="rounded-full bg-white/15 px-3 py-1 text-[11px] font-medium backdrop-blur-sm">
                      Trial locations &amp; status
                    </span>
                    <span className="rounded-full bg-white/15 px-3 py-1 text-[11px] font-medium backdrop-blur-sm">
                      Original criteria kept intact
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Compact 6-capability checklist beneath bento cards */}
          <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { icon: Search, text: 'Search across clinical trial information' },
              { icon: FileSearch, text: 'Search by medical condition & phase' },
              { icon: Sparkles, text: 'AI-assisted eligibility interpretation' },
              { icon: BadgeCheck, text: 'Match, mismatch & unknown classifications' },
              { icon: MapPin, text: 'Trial locations & recruitment status' },
              { icon: Lock, text: 'Transparent details & official source links' },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.text}
                  className="flex items-center gap-3 rounded-2xl border border-border bg-[#F9FBFF] px-4 py-3.5 text-sm font-medium text-royal-night"
                >
                  <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-white text-royal shadow-sm ring-1 ring-border">
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                  <span>{item.text}</span>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION D — Trial Discovery Preview (Real Search + Status Clarity)
         ===================================================================== */}
      <section className="border-b border-border bg-[#F4F7FD] py-20 lg:py-28">
        <div className="container">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-white px-3.5 py-1 text-xs font-medium text-muted-foreground shadow-sm">
              <Search className="size-3 text-royal" aria-hidden="true" />
              Trial Discovery Preview
            </span>
            <h2 className="mt-5 font-serif text-3xl font-normal tracking-[-0.02em] text-royal-night sm:text-5xl">
              Try Live Registry <span className="text-slate-400">Discovery</span>
            </h2>
            <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-muted-foreground">
              Enter a medical condition, intervention, or keyword below to open the live TrialBridge
              discovery workspace connected directly to the public trial API.
            </p>
          </div>

          <div className="mx-auto mt-10 max-w-4xl rounded-3xl border border-royal/15 bg-white p-6 shadow-raised sm:p-8">
            <SearchEntry />
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            <Card className="rounded-2xl border-border bg-white">
              <CardContent className="space-y-2.5 p-6">
                <p className="text-xs font-semibold uppercase tracking-[0.08em] text-royal">
                  01 · Registry Status
                </p>
                <h3 className="font-serif text-xl font-medium text-royal-night">
                  Registry recruitment status
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  Reported by the registry for the study as a whole. &ldquo;Recruiting&rdquo; and
                  &ldquo;Active, not recruiting&rdquo; are shown as clearly distinct states.
                </p>
              </CardContent>
            </Card>
            <Card className="rounded-2xl border-border bg-white">
              <CardContent className="space-y-2.5 p-6">
                <p className="text-xs font-semibold uppercase tracking-[0.08em] text-unknown">
                  02 · Hospital Slots
                </p>
                <h3 className="font-serif text-xl font-medium text-royal-night">
                  Site availability
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  Whether a specific hospital is currently accepting participants. TrialBridge
                  labels this as <strong>UNVERIFIED</strong> unless confirmed by an authorised
                  source.
                </p>
              </CardContent>
            </Card>
            <Card className="rounded-2xl border-border bg-white">
              <CardContent className="space-y-2.5 p-6">
                <p className="text-xs font-semibold uppercase tracking-[0.08em] text-turquoise">
                  03 · Informational Only
                </p>
                <h3 className="font-serif text-xl font-medium text-royal-night">
                  Informational comparison
                </h3>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  How provided details align with published criteria — a starting point for a
                  conversation with a clinician, never a medical decision.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION E — Why TrialBridge?
         ===================================================================== */}
      <section className="border-b border-border bg-white py-20 lg:py-28">
        <div className="container">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-secondary/60 px-3.5 py-1 text-xs font-medium text-muted-foreground">
              Why TrialBridge
            </span>
            <h2 className="mt-5 font-serif text-3xl font-normal tracking-[-0.02em] text-royal-night sm:text-5xl">
              Making Clinical Research{' '}
              <span className="text-slate-400">Easier to Discover</span>
            </h2>
          </div>

          <div className="mt-14 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {WHY_TRIALBRIDGE.map((item) => {
              const Icon = item.icon;
              return (
                <Card
                  key={item.title}
                  className="rounded-2xl border-border bg-white transition-all duration-300 hover:-translate-y-1 hover:border-royal/25 hover:shadow-raised"
                >
                  <CardContent className="space-y-3 p-6">
                    <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-royal-soft text-royal">
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <h3 className="font-serif text-xl font-medium leading-snug text-royal-night">
                      {item.title}
                    </h3>
                    <p className="text-sm leading-relaxed text-muted-foreground">
                      {item.description}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <div className="mt-12">
            <SafetyDisclaimer />
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION F — Final CTA (Royal Blue + Meadow Horizon)
         ===================================================================== */}
      <section className="bg-white py-16 lg:py-24">
        <div className="container">
          <div className="relative overflow-hidden rounded-[2rem] bg-[#143DB8] px-6 py-20 text-center text-white shadow-editorial sm:px-12 lg:py-24">
            <Image
              src="/images/feature-meadow.jpg"
              alt=""
              fill
              sizes="100vw"
              className="object-cover object-bottom opacity-90"
            />
            <div
              aria-hidden="true"
              className="absolute inset-0 bg-gradient-to-b from-[#0E2E96]/95 via-[#1746D0]/75 to-[#153114]/65"
            />

            <div className="relative z-10 mx-auto max-w-2xl">
              <span className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-4 py-1 text-xs font-medium text-white backdrop-blur-md">
                <ShieldCheck className="size-3.5 text-emerald-300" aria-hidden="true" />
                Start exploring today
              </span>
              <h2 className="mt-6 font-serif text-3xl font-normal leading-[1.1] tracking-[-0.02em] text-white sm:text-5xl">
                Your Next Research Opportunity Starts Here.
              </h2>
              <p className="mx-auto mt-4 max-w-xl text-base leading-relaxed text-white/85">
                Explore clinical trials and discover research opportunities that may be relevant to
                you.
              </p>
              <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
                <Button
                  asChild
                  size="lg"
                  className="h-12 rounded-full bg-white px-8 text-sm font-semibold text-royal-night shadow-raised hover:bg-white/90"
                >
                  <Link href="/register">
                    Get Started
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Link>
                </Button>
                <Button
                  asChild
                  size="lg"
                  variant="outline"
                  className="h-12 rounded-full border-white/30 bg-white/10 px-7 text-sm font-medium text-white backdrop-blur-md hover:bg-white/20 hover:text-white"
                >
                  <Link href="/trials">Explore Clinical Trials</Link>
                </Button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
