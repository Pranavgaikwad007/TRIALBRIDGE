'use client';

import {
  ArrowUpRight,
  Building2,
  CalendarClock,
  FileText,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
} from 'lucide-react';
import Link from 'next/link';

import { HospitalAvailabilityNotice } from '@/components/common/notices';
import { EmptyState, QueryErrorState } from '@/components/common/query-state';
import { ResearchMap } from '@/components/sites/research-map';
import { VerificationBadge } from '@/components/sites/verification-badge';
import { AvailabilityBadge, RegistryStatusBadge } from '@/components/trials/status-badge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import {
  meaningfulContacts,
  siteAddress,
  siteDisplayName,
  siteToMarker,
  verificationMeta,
} from '@/lib/geo';
import { useSite, useSiteTrials } from '@/lib/hooks/use-sites';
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

export function CentreDetailView({ siteId }: { siteId: string }) {
  const siteQuery = useSite(siteId);
  const trialsQuery = useSiteTrials(siteId);

  if (siteQuery.isPending) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-5 w-48" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (siteQuery.isError) {
    return (
      <div className="space-y-4">
        <QueryErrorState error={siteQuery.error} onRetry={() => siteQuery.refetch()} />
        <Button asChild variant="outline">
          <Link href="/centres">Back to research centres</Link>
        </Button>
      </div>
    );
  }

  const site = siteQuery.data;
  if (!site) {
    return (
      <EmptyState
        icon={Building2}
        title="Research centre not found"
        description="This research centre could not be found in TrialBridge."
        action={
          <Button asChild variant="outline">
            <Link href="/centres">Back to research centres</Link>
          </Button>
        }
      />
    );
  }

  const name = siteDisplayName(site);
  const address = siteAddress(site);
  const marker = siteToMarker(site);
  const meta = verificationMeta(site.verification_status);
  const contacts = meaningfulContacts(site.contacts);
  const trials = trialsQuery.data?.trials ?? [];

  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <Button asChild variant="link" className="h-auto p-0">
          <Link href="/centres">← Back to research centres</Link>
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          <VerificationBadge status={site.verification_status} />
          <AvailabilityBadge status={site.hospital_availability_status} />
          <Badge variant="muted">{registryLabel(site.registry_source)}</Badge>
        </div>

        <h1 className="text-2xl font-semibold leading-tight tracking-tight text-foreground sm:text-3xl">
          {name}
        </h1>
        {site.facility_name && site.facility_name !== name ? (
          <p className="text-sm text-muted-foreground">{site.facility_name}</p>
        ) : null}
        {address ? (
          <p className="inline-flex items-start gap-2 text-sm text-muted-foreground">
            <MapPin className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
            <span>{address}</span>
          </p>
        ) : null}

        {site.source_url ? (
          <Button asChild variant="outline">
            <a href={site.source_url} target="_blank" rel="noopener noreferrer">
              View external source record
              <ArrowUpRight aria-hidden="true" />
            </a>
          </Button>
        ) : null}
      </div>

      <HospitalAvailabilityNotice />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <MapPin className="size-4 text-primary" aria-hidden="true" />
              Location & map
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <ResearchMap
              markers={marker ? [marker] : []}
              selectedId={marker?.id}
              className="h-[280px] w-full"
              emptyMessage="Coordinates are unavailable for this centre. Its reported address is preserved above."
            />
            <dl className="grid gap-3 sm:grid-cols-2">
              <Field label="City">{site.city ?? 'Not reported'}</Field>
              <Field label="State / province">{site.state ?? 'Not reported'}</Field>
              <Field label="Postal code">{site.postal_code ?? 'Not reported'}</Field>
              <Field label="Country">{site.country ?? 'Not reported'}</Field>
              <Field label="Geocoding status">
                {site.has_coordinates
                  ? `Available (${humanizeEnum(site.geocode_status)})`
                  : `Coordinates unavailable (${humanizeEnum(site.geocode_status)})`}
              </Field>
              <Field label="Availability verified">
                {formatDateTime(site.availability_verified_at)}
              </Field>
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
              Verification & source
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2 rounded-md border border-border bg-secondary/40 p-3">
              <VerificationBadge status={site.verification_status} />
              <p className="text-xs leading-relaxed text-muted-foreground">{meta.description}</p>
            </div>
            <dl className="grid gap-3 sm:grid-cols-2">
              <Field label="Registry source">{registryLabel(site.registry_source)}</Field>
              <Field label="Registry site status">
                {site.registry_site_status ? humanizeEnum(site.registry_site_status) : 'Not reported'}
              </Field>
              <Field label="Verification method">
                {site.verification_method ?? 'Not recorded'}
              </Field>
              <Field label="Verification source">
                {site.verification_source ?? 'Not recorded'}
              </Field>
              <Field label="Last verification">
                {formatDateTime(site.last_verified_at ?? site.verified_at)}
              </Field>
              <Field label="Last registry update">
                {site.registry_last_updated_date
                  ? formatDate(site.registry_last_updated_date)
                  : 'Not reported'}
              </Field>
            </dl>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="size-4 text-primary" aria-hidden="true" />
            Associated clinical trials ({trials.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {trialsQuery.isPending ? (
            <Skeleton className="h-24 w-full" />
          ) : trialsQuery.isError ? (
            <QueryErrorState error={trialsQuery.error} onRetry={() => trialsQuery.refetch()} />
          ) : trials.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No associated clinical trials were returned for this centre.
            </p>
          ) : (
            <ul className="space-y-3">
              {trials.map((trial) => {
                const phase = phaseLabel(trial.study_phase);
                return (
                  <li
                    key={`${trial.registry_source}:${trial.registry_id}`}
                    className="rounded-md border border-border p-4"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <RegistryStatusBadge status={trial.recruitment_status} />
                      {phase ? <Badge variant="outline">{phase}</Badge> : null}
                      <Badge variant="secondary" className="font-mono text-xs">
                        {trial.registry_id}
                      </Badge>
                    </div>
                    <h3 className="mt-2 text-sm font-semibold text-foreground">
                      <Link
                        href={`/trials/${encodeURIComponent(trial.registry_id)}?source=${encodeURIComponent(trial.registry_source)}`}
                        className="underline-offset-4 hover:text-primary hover:underline"
                      >
                        {trial.brief_title ?? trial.official_title}
                      </Link>
                    </h3>
                    <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                      <CalendarClock className="size-3.5" aria-hidden="true" />
                      <span>
                        Registry updated{' '}
                        {trial.registry_last_updated_raw
                          ? formatDate(trial.registry_last_updated_raw)
                          : 'date not reported'}
                      </span>
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Building2 className="size-4 text-primary" aria-hidden="true" />
            Public contact information
          </CardTitle>
        </CardHeader>
        <CardContent>
          {contacts.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No public contact details were reported by the registry for this site.
            </p>
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {contacts.map((contact, idx) => (
                <li key={idx} className="space-y-1 rounded-md border border-border p-3 text-sm">
                  {contact.name ? <p className="font-medium text-foreground">{contact.name}</p> : null}
                  {contact.role ? (
                    <p className="text-xs text-muted-foreground">{humanizeEnum(contact.role)}</p>
                  ) : null}
                  {contact.phone ? (
                    <p className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                      <Phone className="size-3.5" aria-hidden="true" />
                      <span>{contact.phone}</span>
                    </p>
                  ) : null}
                  {contact.email ? (
                    <p className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                      <Mail className="size-3.5" aria-hidden="true" />
                      <span>{contact.email}</span>
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
