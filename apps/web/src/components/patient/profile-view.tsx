'use client';

import { CheckCircle2, Circle, ClipboardList, PencilLine, Sparkles, UserRound } from 'lucide-react';
import Link from 'next/link';

import { PageHeader, Section } from '@/components/common/page-header';
import { EmptyState, QueryErrorState } from '@/components/common/query-state';
import { FactList } from '@/components/patient/fact-list';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { Skeleton } from '@/components/ui/skeleton';
import { usePatientProfile } from '@/lib/hooks/use-patient';
import { profileCompleteness, sexLabel, sourceLabel } from '@/lib/patient';
import { formatDate } from '@/lib/utils';
import type { PatientProfileDetail } from '@/types/api';

const MEDICAL_FACT_TYPES = [
  'CONDITION',
  'MEDICAL_HISTORY',
  'TREATMENT',
  'PROCEDURE',
  'MEDICATION',
  'LABORATORY',
  'ALLERGY',
] as const;

/** Full patient profile: completeness, identifiers and recorded facts. */
export function ProfileView() {
  const { data, isPending, error, refetch } = usePatientProfile();

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <PageHeader
        eyebrow="Patient profile"
        title={data?.display_label || 'Your patient profile'}
        description="This is everything recorded about you. Only what you entered appears here, and each entry keeps its own source and date."
        actions={
          <>
            <Button asChild variant="outline">
              <Link href="/app/profile/onboarding">
                <PencilLine aria-hidden="true" />
                Edit information
              </Link>
            </Button>
            <Button asChild>
              <Link href="/app/matches">
                <Sparkles aria-hidden="true" />
                Find matching trials
              </Link>
            </Button>
          </>
        }
      />

      {isPending ? (
        <ProfileSkeleton />
      ) : error ? (
        <QueryErrorState error={error} onRetry={() => void refetch()} />
      ) : data ? (
        <>
          <CompletenessCard profile={data} />
          <HeaderCard profile={data} />
          <Section title="Recorded information" description="Grouped by type, with the source of each entry.">
            <Card>
              <CardContent className="p-6">
                <FactList facts={data.facts} />
              </CardContent>
            </Card>
          </Section>
        </>
      ) : null}
    </div>
  );
}

/**
 * Medical information workspace.
 *
 * Deliberately narrower than the full profile: only the fact types that map onto
 * trial eligibility criteria are listed here.
 */
export function MedicalInfoView() {
  const { data, isPending, error, refetch } = usePatientProfile();

  const medicalFacts =
    data?.facts.filter((fact) => (MEDICAL_FACT_TYPES as readonly string[]).includes(fact.fact_type)) ??
    [];

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <PageHeader
        eyebrow="Patient workspace"
        title="Medical information"
        description="The medical details available for comparison against study criteria."
        actions={
          <Button asChild variant="outline">
            <Link href="/app/profile/onboarding">
              <PencilLine aria-hidden="true" />
              Add information
            </Link>
          </Button>
        }
      />

      {isPending ? (
        <ProfileSkeleton />
      ) : error ? (
        <QueryErrorState error={error} onRetry={() => void refetch()} />
      ) : data ? (
        <>
          <CompletenessCard profile={data} />

          <Section
            title="Comparable medical information"
            description="A study comparison can only use what is recorded here."
          >
            {medicalFacts.length > 0 ? (
              <Card>
                <CardContent className="p-6">
                  <FactList facts={medicalFacts} />
                </CardContent>
              </Card>
            ) : (
              <EmptyState
                icon={ClipboardList}
                title="No medical information recorded yet"
                description="Add conditions, history, treatments, medications or laboratory measurements to give matching more to work with. Nothing is assumed from a blank section."
                action={
                  <Button asChild>
                    <Link href="/app/profile/onboarding">Add medical information</Link>
                  </Button>
                }
              />
            )}
          </Section>

          <p className="text-xs leading-relaxed text-muted-foreground">
            A criterion that cannot be evaluated from this information is reported as UNKNOWN rather
            than being treated as satisfied or failed.
          </p>
        </>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ */

function CompletenessCard({ profile }: { profile: PatientProfileDetail }) {
  const completeness = profileCompleteness(profile);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <UserRound className="size-4 text-primary" aria-hidden="true" />
          Profile completion
        </CardTitle>
        <CardDescription>
          How much of the information matching can use has been supplied. This measures recorded
          information only — it is not a health or risk score.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium text-foreground">
              {completeness.completed} of {completeness.total} areas covered
            </span>
            <span className="text-muted-foreground">{completeness.percent}%</span>
          </div>
          <Progress
            value={completeness.percent}
            className="mt-2"
            aria-label={`Profile completion ${completeness.percent} percent`}
          />
        </div>

        <ul className="grid gap-2 sm:grid-cols-2">
          {completeness.sections.map((section) => (
            <li key={section.id} className="flex items-start gap-2 text-sm">
              {section.complete ? (
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-match-foreground" aria-hidden="true" />
              ) : (
                <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              )}
              <span>
                <span className="text-foreground">{section.label}</span>
                <span className="sr-only">: {section.complete ? 'complete' : 'incomplete'}. </span>
                <span className="block text-xs text-muted-foreground">{section.hint}</span>
              </span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

function HeaderCard({ profile }: { profile: PatientProfileDetail }) {
  const rows: { label: string; value: string | null }[] = [
    { label: 'Age', value: profile.age_years != null ? `${profile.age_years} years` : null },
    { label: 'Date of birth', value: profile.date_of_birth ? formatDate(profile.date_of_birth) : null },
    { label: 'Sex', value: sexLabel(profile.sex) },
    { label: 'Country', value: profile.country },
    { label: 'City', value: profile.city },
    { label: 'State or region', value: profile.region },
    { label: 'Information source', value: sourceLabel(profile.source) },
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile details</CardTitle>
        <CardDescription>
          Profiles are identified by an id, not by name. This build stores no direct identifiers.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="muted">Version {profile.profile_version}</Badge>
          <Badge variant="secondary">{profile.fact_count} recorded entries</Badge>
          <span className="font-mono text-xs text-muted-foreground">{profile.id}</span>
        </div>

        <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
          {rows.map((row) => (
            <div key={row.label} className="flex items-baseline justify-between gap-3 border-b border-border/60 py-1.5">
              <dt className="text-xs text-muted-foreground">{row.label}</dt>
              <dd className={row.value ? 'text-sm text-foreground' : 'text-sm text-muted-foreground'}>
                {row.value ?? 'Not provided'}
              </dd>
            </div>
          ))}
        </dl>

        <p className="text-xs text-muted-foreground">
          Created {formatDate(profile.created_at)} · Last updated {formatDate(profile.updated_at)}.
          Editing creates a new profile version.
        </p>
      </CardContent>
    </Card>
  );
}

function ProfileSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <Skeleton className="h-52 w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}
