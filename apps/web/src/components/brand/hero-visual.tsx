import { Bookmark, MapPin, Search, Sparkles } from 'lucide-react';

import { Badge } from '@/components/ui/badge';

/**
 * Decorative hero composition.
 *
 * Purely illustrative and marked `aria-hidden` — it contains no medical claims
 * and no fabricated statistics. It echoes the real interface language (registry
 * status, phase, locations, criterion outcomes) so it stays honest about what
 * the product actually does.
 */
export function HeroVisual() {
  return (
    <div aria-hidden="true" className="relative select-none">
      <div className="absolute -inset-6 -z-10 rounded-[2rem] bg-primary-muted/70 blur-2xl" />

      <div className="relative overflow-hidden rounded-2xl border border-border bg-card shadow-raised">
        {/* Search bar mock */}
        <div className="flex items-center gap-2 border-b border-border bg-background/60 px-4 py-3">
          <Search className="size-4 text-muted-foreground" />
          <span className="text-sm text-muted-foreground">cancer immunotherapy in India</span>
          <Badge variant="accent" className="ml-auto">
            <Sparkles className="size-3" />
            Smart match
          </Badge>
        </div>

        <div className="space-y-3 p-4">
          <article className="rounded-lg border border-border bg-card p-3 shadow-card">
            <div className="flex items-center gap-2">
              <Badge variant="match">Recruiting</Badge>
              <Badge variant="outline">Phase 2</Badge>
            </div>
            <p className="mt-2 text-sm font-medium leading-snug text-foreground">
              A study of an investigational therapy in adults
            </p>
            <p className="mt-1 inline-flex items-center gap-1 text-xs text-muted-foreground">
              <MapPin className="size-3" />
              India · Multi-site
            </p>
            <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1">
                <span className="size-2 rounded-full bg-match" /> Matched
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="size-2 rounded-full bg-unknown" /> Needs info
              </span>
              <Bookmark className="ml-auto size-3.5" />
            </div>
          </article>

          <div className="rounded-lg border border-dashed border-border bg-secondary/40 p-3">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Criterion-level view
            </p>
            <div className="mt-2 space-y-1.5">
              <div className="flex items-center gap-2 text-xs">
                <span className="size-2 rounded-full bg-match" />
                <span className="text-foreground">Age requirement satisfied</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="size-2 rounded-full bg-unknown" />
                <span className="text-muted-foreground">Additional information needed</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="size-2 rounded-full bg-conflict" />
                <span className="text-muted-foreground">Conflicts with a published criterion</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
