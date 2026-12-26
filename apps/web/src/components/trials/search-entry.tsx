'use client';

import { ArrowRight, Search } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { cn } from '@/lib/utils';

const EXAMPLE_QUERIES = [
  'Type 2 diabetes',
  'Breast cancer in India',
  "Parkinson's disease",
  'Cardiovascular studies',
];

/**
 * Landing-page / header search entry point.
 *
 * Submitting navigates to the discovery page with the query. Nothing is fetched
 * here — the discovery page owns retrieval so there is a single source of truth
 * for results.
 */
export function SearchEntry({
  className,
  compact = false,
}: {
  className?: string;
  compact?: boolean;
}) {
  const t = useTranslations();
  const router = useRouter();
  const [query, setQuery] = React.useState('');

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = query.trim();
    router.push(trimmed ? `/trials?q=${encodeURIComponent(trimmed)}` : '/trials');
  }

  return (
    <div className={cn('w-full', className)}>
      <form onSubmit={submit} role="search" className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Label htmlFor={compact ? 'hero-search' : 'landing-search'} className="sr-only">
            {t('searchLabel')}
          </Label>
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            id={compact ? 'hero-search' : 'landing-search'}
            name="q"
            type="search"
            autoComplete="off"
            placeholder={t('placeholder')}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className={cn(
              'rounded-full border-border bg-secondary/40 pl-10 pr-4 text-sm text-foreground shadow-none focus-visible:bg-white',
              compact ? 'h-11' : 'h-12 text-base',
            )}
          />
        </div>
        <Button
          type="submit"
          size="lg"
          className={cn(
            'rounded-full bg-royal-night px-5 text-white hover:bg-royal-night/90 sm:w-auto',
            compact ? 'h-11 text-sm' : 'h-12',
          )}
        >
          <span>{compact ? 'Search Trials' : t('explore')}</span>
          <ArrowRight className="size-4" aria-hidden="true" />
        </Button>
      </form>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-[11px] font-medium text-muted-foreground">Try:</span>
        {EXAMPLE_QUERIES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => setQuery(example)}
            className="rounded-full border border-border bg-white px-2.5 py-1 text-[11.5px] font-medium text-muted-foreground transition-colors hover:border-royal/40 hover:bg-royal-soft hover:text-royal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}

export { EXAMPLE_QUERIES };
