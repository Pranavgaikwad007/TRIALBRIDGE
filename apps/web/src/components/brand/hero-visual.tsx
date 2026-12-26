import {
  Bookmark,
  CheckCircle2,
  ClipboardList,
  Compass,
  HelpCircle,
  LayoutDashboard,
  MapPin,
  Search,
  Sparkles,
  XCircle,
} from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { SearchEntry } from '@/components/trials/search-entry';

/**
 * Wide floating TrialBridge workspace preview displayed inside the hero.
 *
 * The search bar is fully functional and navigates straight to `/trials`.
 * The preview cards below are explicitly illustrative UI examples showing the
 * real three-state criterion language (MATCH / UNKNOWN / DOES_NOT_MATCH) —
 * they contain no fabricated patient statistics or fake hospital claims.
 */
export function HeroVisual() {
  return (
    <div className="relative mx-auto w-full max-w-[1040px] animate-fade-in">
      {/* Subtle bright rim behind window */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-x-6 -top-6 bottom-12 rounded-[2.5rem] bg-white/10 blur-2xl"
      />

      <div className="relative overflow-hidden rounded-2xl border border-white/60 bg-white shadow-editorial sm:rounded-[1.35rem]">
        {/* Top window bar */}
        <div className="flex items-center justify-between gap-3 border-b border-border/80 bg-[#F8FAFE] px-4 py-3 sm:px-5">
          <div className="flex items-center gap-3 min-w-0">
            <div className="hidden items-center gap-1.5 sm:flex" aria-hidden="true">
              <span className="size-2.5 rounded-full bg-slate-200" />
              <span className="size-2.5 rounded-full bg-slate-200" />
              <span className="size-2.5 rounded-full bg-slate-200" />
            </div>
            <div className="flex items-center gap-2 text-xs text-muted-foreground min-w-0 truncate">
              <span className="font-semibold text-royal-night">TrialBridge</span>
              <span aria-hidden="true" className="text-border">
                /
              </span>
              <span className="truncate">Clinical Trial Discovery Workspace</span>
            </div>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-royal/15 bg-royal-soft px-2.5 py-0.5 text-[11px] font-medium text-royal">
            <Sparkles className="size-3 text-turquoise" aria-hidden="true" />
            Interactive Search
          </span>
        </div>

        {/* Workspace body: mini sidebar + main canvas */}
        <div className="grid lg:grid-cols-[200px_1fr]">
          {/* Mini sidebar */}
          <aside
            aria-hidden="true"
            className="hidden flex-col gap-1 border-r border-border/70 bg-[#FAFBFD] p-4 lg:flex"
          >
            <p className="px-2.5 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Workspace
            </p>
            {[
              { icon: LayoutDashboard, label: 'Overview', active: false },
              { icon: Search, label: 'Discover Trials', active: true },
              { icon: Sparkles, label: 'Eligibility Match', active: false },
              { icon: ClipboardList, label: 'Medical Profile', active: false },
              { icon: Compass, label: 'Research Centres', active: false },
              { icon: Bookmark, label: 'Saved Studies', active: false },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.label}
                  className={
                    item.active
                      ? 'flex items-center gap-2.5 rounded-lg bg-royal-soft px-2.5 py-2 text-xs font-semibold text-royal'
                      : 'flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-muted-foreground'
                  }
                >
                  <Icon className="size-3.5 shrink-0" />
                  <span>{item.label}</span>
                </div>
              );
            })}
            <div className="mt-auto rounded-xl border border-border bg-white p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                Data Notice
              </p>
              <p className="mt-1 text-[11px] leading-snug text-muted-foreground">
                Public registry metadata. Hospital slots remain UNVERIFIED until confirmed.
              </p>
            </div>
          </aside>

          {/* Main preview canvas */}
          <div className="bg-dot-grid p-4 sm:p-6">
            {/* Real functional search entry right inside the hero preview */}
            <div className="rounded-xl border border-border bg-white p-3 shadow-card sm:p-4">
              <SearchEntry compact />
            </div>

            {/* Illustrative criterion-level workflow preview */}
            <div
              aria-hidden="true"
              className="mt-4 grid gap-3.5 md:grid-cols-[1.15fr_0.85fr]"
            >
              {/* Sample trial card */}
              <div className="rounded-xl border border-border bg-white p-4 shadow-card">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="match">Recruiting</Badge>
                    <Badge variant="outline">Phase 3</Badge>
                    <Badge variant="muted">Illustrative preview</Badge>
                  </div>
                  <Bookmark className="size-4 text-muted-foreground/60" />
                </div>
                <p className="mt-3 font-serif text-lg font-medium leading-snug text-royal-night">
                  Example Interventional Study Record
                </p>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                  Registry records preserve official title, conditions, phase, study sites, and
                  direct links to the primary clinical trial source.
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-border/70 pt-3 text-[11px] text-muted-foreground">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="size-3 text-royal" />
                    Multi-site locations
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-unknown-soft px-2 py-0.5 font-medium text-unknown-foreground">
                    Site slots: UNVERIFIED
                  </span>
                </div>
              </div>

              {/* Three-state criterion panel */}
              <div className="rounded-xl border border-border bg-white p-4 shadow-card">
                <div className="flex items-center justify-between">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                    Criterion Breakdown
                  </p>
                  <span className="text-[10px] font-medium text-turquoise">3-State Logic</span>
                </div>
                <div className="mt-3 space-y-2">
                  <div className="flex items-center gap-2.5 rounded-lg bg-match-soft/70 px-3 py-2 text-xs">
                    <CheckCircle2 className="size-3.5 shrink-0 text-match" />
                    <span className="font-medium text-match-foreground">MATCH</span>
                    <span className="ml-auto text-[11px] text-match-foreground/80">
                      Age requirement
                    </span>
                  </div>
                  <div className="flex items-center gap-2.5 rounded-lg bg-unknown-soft/80 px-3 py-2 text-xs">
                    <HelpCircle className="size-3.5 shrink-0 text-unknown" />
                    <span className="font-medium text-unknown-foreground">UNKNOWN</span>
                    <span className="ml-auto text-[11px] text-unknown-foreground/80">
                      More info needed
                    </span>
                  </div>
                  <div className="flex items-center gap-2.5 rounded-lg bg-conflict-soft/80 px-3 py-2 text-xs">
                    <XCircle className="size-3.5 shrink-0 text-conflict" />
                    <span className="font-medium text-conflict-foreground">DOES NOT MATCH</span>
                    <span className="ml-auto text-[11px] text-conflict-foreground/80">
                      Prior criterion
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
