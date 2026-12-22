'use client';

import { useQuery } from '@tanstack/react-query';
import {
  ArrowUpRight,
  Building2,
  CalendarDays,
  ExternalLink,
  FileText,
  Info,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
} from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { EmptyState, QueryErrorState } from '@/components/common/query-state';
import { HospitalAvailabilityNotice, SafetyDisclaimer } from '@/components/common/notices';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { Skeleton } from '@/components/ui/skeleton';
import { AvailabilityBadge, RegistryStatusBadge } from '@/components/trials/status-badge';
import { SaveTrialButton } from '@/components/trials/save-trial-button';
import { getTrial, getTrialEligibilityCriteria } from '@/lib/api/endpoints';
import { queryKeys } from '@/lib/api/query-keys';
import { useRecentlyViewed } from '@/lib/hooks/use-recently-viewed';
import { phaseLabel, registryLabel } from '@/lib/trials';
import { formatDate, formatDateTime, humanizeEnum } from '@/lib/utils';

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="text-sm text-foreground">{children}</dd>
    </div>
  );
}

function SectionCard({
  title,
  icon: Icon,
  children,
  id,
}: {
  title: string;
  icon?: React.ComponentType<{ className?: string; 'aria-hidden'?: boolean | 'true' | 'false' }>;
  children: React.ReactNode;
  id?: string;
}) {
  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          {Icon ? <Icon className="size-4 text-primary" aria-hidden="true" /> : null}
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function interventionLabel(item: Record<string, unknown>): { name: string; type?: string; description?: string } {
  const name = typeof item.name === 'string' ? item.name : 'Unnamed intervention';
  const type = typeof item.type === 'string' ? item.type : undefined;
  const description = typeof item.description === 'string' ? item.description : undefined;
  return { name, type, description };
}

export function TrialDetailView({
  registryId,
  registrySource,
}: {
  registryId: string;
  registrySource?: string;
}) {
  const { recordView } = useRecentlyViewed();

  const trialQuery = useQuery({
    queryKey: queryKeys.trials.detail(registryId, registrySource),
    queryFn: ({ signal }) => getTrial(registryId, registrySource, signal),
  });

  const trial = trialQuery.data;

  const eligibilityQuery = useQuery({
    queryKey: queryKeys.trials.eligibility(registryId, registrySource),
    queryFn: ({ signal }) =>
      getTrialEligibilityCriteria(registryId, { registrySource }, signal),
    enabled: Boolean(trial),
    retry: false,
  });

  React.useEffect(() => {
    if (!trial) return;
    recordView({
      registryId: trial.registry_id,
      registrySource: trial.registry_source,
      title: trial.brief_title ?? trial.official_title,
      conditions: trial.conditions ?? [],
      recruitmentStatus: trial.recruitment_status,
      viewedAt: new Date().toISOString(),
    });
    // Only re-record when the identity of the trial changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [trial?.registry_id, trial?.registry_source]);

  if (trialQuery.isPending) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (trialQuery.isError) {
    return (
      <div className="space-y-4">
        <QueryErrorState error={trialQuery.error} onRetry={() => trialQuery.refetch()} />
        <Button asChild variant="outline">
          <Link href="/trials">Back to discovery</Link>
        </Button>
      </div>
    );
  }

  if (!trial) {
    return (
      <EmptyState
        icon={FileText}
        title="Trial not found"
        description="This trial could not be found in the TrialBridge registry data."
        action={
          <Button asChild variant="outline">
            <Link href="/trials">Back to discovery</Link>
          </Button>
        }
      />
    );
  }

  const phase = phaseLabel(trial.study_phase);
  const title = trial.brief_title ?? trial.official_title;
  const structured = eligibilityQuery.data;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="space-y-4">
        <Button asChild variant="link" className="h-auto p-0">
          <Link href="/trials">← Back to discovery</Link>
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          <RegistryStatusBadge status={trial.recruitment_status} />
          {phase ? <Badge variant="outline">{phase}</Badge> : null}
          <Badge variant="muted">{registryLabel(trial.registry_source)}</Badge>
          <Badge variant="secondary">{trial.registry_id}</Badge>
        </div>

        <h1 className="text-2xl font-semibold leading-tight tracking-tight text-foreground sm:text-3xl">
          {title}
        </h1>
        {trial.brief_title && trial.official_title !== trial.brief_title ? (
          <p className="text-sm text-muted-foreground">{trial.official_title}</p>
        ) : null}

        <div className="flex flex-wrap items-center gap-2">
          <SaveTrialButton
            size="default"
            trial={{
              registryId: trial.registry_id,
              registrySource: trial.registry_source,
              title,
              conditions: trial.conditions ?? [],
              recruitmentStatus: trial.recruitment_status,
              studyPhase: trial.study_phase,
              countries: Array.from(
                new Set(trial.locations.map((location) => location.country).filter(Boolean) as string[]),
              ),
              registryLastUpdatedRaw: trial.registry_last_updated_raw,
              sourceUrl: trial.registry_url,
            }}
          />
          {trial.registry_url ? (
            <Button asChild variant="outline">
              <a href={trial.registry_url} target="_blank" rel="noopener noreferrer">
                View official registry record
                <ArrowUpRight aria-hidden="true" />
              </a>
            </Button>
          ) : null}
        </div>
      </div>

      <HospitalAvailabilityNotice />

      {/* Overview */}
      <SectionCard title="Trial overview" icon={FileText}>
        <div className="space-y-4">
          {trial.conditions.length > 0 ? (
            <div className="flex flex-wrap gap-1.5">
              {trial.conditions.map((condition) => (
                <Badge key={condition} variant="secondary">
                  {condition}
                </Badge>
              ))}
            </div>
          ) : null}
          <p className="text-sm leading-relaxed text-foreground">
            {trial.brief_summary ?? 'No brief summary was reported by the registry.'}
          </p>
          {trial.detailed_description ? (
            <details className="rounded-md border border-border bg-secondary/40 p-3">
              <summary className="cursor-pointer text-sm font-medium text-foreground">
                Detailed description (as reported by the registry)
              </summary>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                {trial.detailed_description}
              </p>
            </details>
          ) : null}
        </div>
      </SectionCard>

      {/* Design */}
      <SectionCard title="Study design" icon={ShieldCheck}>
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Study type">{trial.study_type ? humanizeEnum(trial.study_type) : 'Not reported'}</Field>
          <Field label="Phase">
            {trial.phases.length > 0 ? trial.phases.map((item) => phaseLabel(item) ?? item).join(', ') : 'Not reported'}
          </Field>
          <Field label="Enrollment">
            {trial.enrollment_count != null
              ? `${trial.enrollment_count}${trial.enrollment_type ? ` (${humanizeEnum(trial.enrollment_type)})` : ''}`
              : 'Not reported'}
          </Field>
          <Field label="Sex eligible">
            {trial.sex && trial.sex !== 'ALL' ? humanizeEnum(trial.sex) : 'All'}
          </Field>
          <Field label="Age range">
            {trial.minimum_age || trial.maximum_age
              ? `${trial.minimum_age ?? 'No minimum'} – ${trial.maximum_age ?? 'No maximum'}`
              : 'Not reported'}
          </Field>
          <Field label="Healthy volunteers">
            {trial.healthy_volunteers == null
              ? 'Not reported'
              : trial.healthy_volunteers
                ? 'Accepted'
                : 'Not accepted'}
          </Field>
        </dl>
      </SectionCard>

      {/* Interventions */}
      {trial.interventions.length > 0 ? (
        <SectionCard title="Interventions" icon={Building2}>
          <ul className="space-y-3">
            {trial.interventions.map((raw, index) => {
              const item = interventionLabel(raw);
              return (
                <li key={`${item.name}-${index}`} className="rounded-md border border-border p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-foreground">{item.name}</span>
                    {item.type ? <Badge variant="muted">{humanizeEnum(item.type)}</Badge> : null}
                  </div>
                  {item.description ? (
                    <p className="mt-1 text-sm text-muted-foreground">{item.description}</p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </SectionCard>
      ) : null}

      {/* Eligibility */}
      <SectionCard title="Eligibility criteria" icon={Info} id="eligibility">
        <div className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Registry wording is reproduced exactly as published. Structured extraction is shown
            alongside it and never replaces it.
          </p>

          {trial.eligibility_criteria_raw ? (
            <div className="rounded-md bg-secondary/50 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Original registry wording
              </p>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-foreground">
                {trial.eligibility_criteria_raw}
              </p>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No eligibility criteria text was reported by the registry.
            </p>
          )}

          {eligibilityQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-4 w-48" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : eligibilityQuery.isError ? (
            <p className="rounded-md border border-unknown/30 bg-unknown-soft px-3 py-2 text-xs text-unknown-foreground">
              Structured criteria could not be retrieved right now. The original registry wording
              above remains the authoritative source.
            </p>
          ) : structured && structured.criteria.length > 0 ? (
            <div className="space-y-3">
              <p className="text-sm font-medium text-foreground">
                Structured criteria ({structured.inclusion_count} inclusion ·{' '}
                {structured.exclusion_count} exclusion)
              </p>
              <ul className="space-y-2">
                {structured.criteria.map((criterion) => (
                  <li
                    key={criterion.criterion_id}
                    className="rounded-md border border-border border-l-4 border-l-border p-3"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={criterion.classification === 'EXCLUSION' ? 'conflict' : 'outline'}>
                        {criterion.classification === 'EXCLUSION' ? 'Exclusion' : 'Inclusion'}
                      </Badge>
                      <Badge variant="muted">{humanizeEnum(criterion.category)}</Badge>
                      {criterion.requires_review ? (
                        <Badge variant="unknown">Needs review</Badge>
                      ) : null}
                    </div>
                    <p className="mt-2 text-sm leading-relaxed text-foreground">
                      {criterion.original_text}
                    </p>
                  </li>
                ))}
              </ul>
              <p className="text-xs text-muted-foreground">{structured.notice}</p>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No structured criteria are available for this trial.
            </p>
          )}
        </div>
      </SectionCard>

      {/* Locations */}
      <SectionCard title={`Study locations (${trial.locations.length})`} icon={MapPin}>
        {trial.locations.length === 0 ? (
          <p className="text-sm text-muted-foreground">No study locations were reported.</p>
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {trial.locations.map((location) => (
              <li key={location.id} className="rounded-md border border-border p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      <Link
                        href={`/centres/${encodeURIComponent(location.id)}`}
                        className="underline-offset-4 hover:text-primary hover:underline"
                      >
                        {location.facility_name ?? 'Facility not named'}
                      </Link>
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {[location.city, location.state, location.country].filter(Boolean).join(', ') ||
                        'Location not reported'}
                    </p>
                  </div>
                  <AvailabilityBadge status={location.hospital_availability_status} />
                </div>
                {location.registry_site_status ? (
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    Registry site status: {humanizeEnum(location.registry_site_status)}
                  </p>
                ) : null}
                {location.contacts.length > 0 ? (
                  <ul className="mt-2 space-y-1">
                    {location.contacts.slice(0, 2).map((contact, index) => (
                      <li key={index} className="text-xs text-muted-foreground">
                        {contact.name ? <span className="text-foreground">{contact.name}</span> : null}
                        {contact.phone ? ` · ${contact.phone}` : ''}
                        {contact.email ? ` · ${contact.email}` : ''}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      {/* Recruitment status history */}
      <SectionCard title="Recruitment status" icon={ShieldCheck}>
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <RegistryStatusBadge status={trial.recruitment_status} />
            {trial.raw_status ? (
              <span className="text-xs text-muted-foreground">Registry raw value: {trial.raw_status}</span>
            ) : null}
          </div>
          {trial.why_stopped ? (
            <p className="text-sm text-muted-foreground">Reason stopped: {trial.why_stopped}</p>
          ) : null}
          {trial.status_history.length > 0 ? (
            <ul className="space-y-2">
              {trial.status_history.map((entry) => (
                <li key={entry.id} className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <RegistryStatusBadge status={entry.new_status} />
                  <span>
                    {entry.previous_status ? `${humanizeEnum(entry.previous_status)} → ` : ''}
                    recorded {formatDate(entry.registry_last_updated_date ?? entry.changed_at)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted-foreground">No status changes have been recorded.</p>
          )}
        </div>
      </SectionCard>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Important dates */}
        <SectionCard title="Important dates" icon={CalendarDays}>
          <dl className="grid gap-4 sm:grid-cols-2">
            <Field label="Study start">{trial.start_date_raw ?? formatDate(trial.start_date)}</Field>
            <Field label="Primary completion">
              {trial.primary_completion_date_raw ?? formatDate(trial.primary_completion_date)}
            </Field>
            <Field label="Study completion">
              {trial.completion_date_raw ?? formatDate(trial.completion_date)}
            </Field>
            <Field label="Registry first posted">
              {formatDate(trial.registry_first_posted_date)}
            </Field>
            <Field label="Registry last updated">
              {trial.registry_last_updated_raw ?? formatDate(trial.registry_last_updated_date)}
            </Field>
            <Field label="Status verified">
              {formatDate(trial.registry_status_verified_date)}
            </Field>
          </dl>
        </SectionCard>

        {/* Registry information */}
        <SectionCard title="Registry information" icon={ExternalLink}>
          <dl className="grid gap-4">
            <Field label="Registry">{registryLabel(trial.registry_source)}</Field>
            <Field label="Registry identifier">
              <span className="font-mono text-xs">{trial.registry_id}</span>
            </Field>
            <Field label="Source">
              {trial.registry_url ? (
                <a
                  href={trial.registry_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
                >
                  {trial.registry_url}
                  <ArrowUpRight className="size-3.5" aria-hidden="true" />
                </a>
              ) : (
                'Not available'
              )}
            </Field>
            <Field label="Last checked by TrialBridge">
              {formatDateTime(trial.last_fetched_at)}
            </Field>
            {trial.freshness ? (
              <Field label="Data freshness">
                <span className="inline-flex flex-wrap items-center gap-2">
                  <Badge variant="outline">{humanizeEnum(trial.freshness.status)}</Badge>
                  <span className="text-xs text-muted-foreground">{trial.freshness.explanation}</span>
                </span>
              </Field>
            ) : null}
            {trial.lead_sponsor_name ? (
              <Field label="Lead sponsor">
                {trial.lead_sponsor_name}
                {trial.lead_sponsor_class ? (
                  <span className="text-muted-foreground"> · {humanizeEnum(trial.lead_sponsor_class)}</span>
                ) : null}
              </Field>
            ) : null}
          </dl>
        </SectionCard>
      </div>

      {/* Contacts */}
      {trial.central_contacts.length > 0 ? (
        <SectionCard title="Contact information" icon={Mail}>
          <ul className="grid gap-3 sm:grid-cols-2">
            {trial.central_contacts.map((contact, index) => (
              <li key={index} className="rounded-md border border-border p-3 text-sm">
                <p className="font-medium text-foreground">{contact.name ?? 'Contact'}</p>
                {contact.role ? <p className="text-xs text-muted-foreground">{contact.role}</p> : null}
                <div className="mt-1.5 space-y-1 text-xs text-muted-foreground">
                  {contact.phone ? (
                    <p className="inline-flex items-center gap-1.5">
                      <Phone className="size-3.5" aria-hidden="true" />
                      {contact.phone}
                      {contact.phone_ext ? ` ext. ${contact.phone_ext}` : ''}
                    </p>
                  ) : null}
                  {contact.email ? (
                    <p className="inline-flex items-center gap-1.5">
                      <Mail className="size-3.5" aria-hidden="true" />
                      {contact.email}
                    </p>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        </SectionCard>
      ) : null}

      <Separator />

      {trial.freshness?.source_url ? (
        <p className="text-xs text-muted-foreground">
          Source: {trial.freshness.data_source} ·{' '}
          <a
            href={trial.freshness.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-4 hover:text-foreground"
          >
            view original record
          </a>
        </p>
      ) : null}

      <SafetyDisclaimer />
    </div>
  );
}
