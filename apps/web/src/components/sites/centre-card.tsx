import { ArrowUpRight, Building2, CalendarClock, MapPin, Navigation } from 'lucide-react';
import Link from 'next/link';

import { VerificationBadge } from '@/components/sites/verification-badge';
import { AvailabilityBadge } from '@/components/trials/status-badge';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import {
  formatDistanceKm,
  siteAddress,
  siteDisplayName,
  siteHasCoordinates,
  siteHref,
} from '@/lib/geo';
import { registryLabel } from '@/lib/trials';
import { cn, formatDate, humanizeEnum } from '@/lib/utils';
import type { ResearchSite } from '@/types/api';

/**
 * A single research centre card for list/sidebar discovery views.
 *
 * Shows record verification and site-level availability separately so an
 * unverified or registry-listed centre is never mistaken for an open slot.
 */
export function CentreCard({
  site,
  selected = false,
  onSelect,
  className,
}: {
  site: ResearchSite;
  selected?: boolean;
  onSelect?: (site: ResearchSite) => void;
  className?: string;
}) {
  const name = siteDisplayName(site);
  const address = siteAddress(site);
  const distance = formatDistanceKm(site.distance_km);
  const href = siteHref(site.id);
  const hasCoords = siteHasCoordinates(site);

  return (
    <Card
      className={cn(
        'transition-all duration-200 hover:border-royal/25 hover:shadow-raised',
        selected && 'border-primary ring-1 ring-primary/30',
        className,
      )}
    >
      <article className="flex flex-col gap-3 p-6">
        <div className="flex flex-wrap items-center gap-2">
          <VerificationBadge status={site.verification_status} />
          <AvailabilityBadge status={site.hospital_availability_status} />
          {distance ? (
            <Badge variant="outline" className="gap-1 font-medium">
              <Navigation className="size-3" aria-hidden="true" />
              {distance}
            </Badge>
          ) : null}
          {!hasCoords ? <Badge variant="muted">Coordinates unavailable</Badge> : null}
        </div>

        <h3 className="font-serif text-xl font-medium leading-snug tracking-[-0.015em]">
          <Link
            href={href}
            className="rounded-sm text-royal-night underline-offset-4 hover:text-royal hover:underline focus-visible:outline-none"
          >
            {name}
          </Link>
        </h3>

        {address ? (
          <p className="inline-flex items-start gap-1.5 text-sm text-muted-foreground">
            <MapPin className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
            <span>{address}</span>
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">Address not reported by registry.</p>
        )}

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <Building2 className="size-3.5" aria-hidden="true" />
            <span>{registryLabel(site.registry_source)}</span>
          </span>
          {site.registry_site_status ? (
            <span>Site registry status: {humanizeEnum(site.registry_site_status)}</span>
          ) : null}
          <span className="inline-flex items-center gap-1.5">
            <CalendarClock className="size-3.5" aria-hidden="true" />
            <span>
              Updated{' '}
              {site.registry_last_updated_date
                ? formatDate(site.registry_last_updated_date)
                : 'not reported'}
            </span>
          </span>
        </div>

        <div className="mt-1 flex flex-wrap items-center gap-2 border-t border-border pt-3">
          <Link
            href={href}
            className="inline-flex h-9 items-center rounded-md px-3 text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none"
          >
            View centre details
          </Link>
          {onSelect && hasCoords ? (
            <button
              type="button"
              onClick={() => onSelect(site)}
              className="inline-flex h-9 items-center rounded-md px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Show on map
            </button>
          ) : null}
          {site.source_url ? (
            <a
              href={site.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
            >
              Source
              <ArrowUpRight className="size-3.5" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </article>
    </Card>
  );
}
