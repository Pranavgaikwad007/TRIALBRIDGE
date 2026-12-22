'use client';

import { Search } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { cn } from '@/lib/utils';

const EXAMPLE_QUERIES = [
  'Clinical trials for Type 2 diabetes',
  'Cancer immunotherapy trials in India',
  "Studies investigating Parkinson's disease",
  'Clinical trials for cardiovascular conditions',
];

/**
 * Landing-page / header search entry point.
 *
 * Submitting navigates to the discovery page with the query. Nothing is fetched
 * here — the discovery page owns retrieval so there is a single source of truth
 * for results.
 */
export function SearchEntry({ className }: { className?: string }) {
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
        <div className="flex-1">
          <Label htmlFor="landing-search" className="sr-only">
            {t('searchLabel')}
          </Label>
          <Input
            id="landing-search"
            name="q"
            type="search"
            autoComplete="off"
            placeholder={t('placeholder')}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="h-12 bg-card text-base"
          />
        </div>
        <Button type="submit" size="lg" className="h-12 sm:w-auto">
          <Search aria-hidden="true" />
          {t('explore')}
        </Button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {EXAMPLE_QUERIES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => setQuery(example)}
            className="rounded-full border border-border bg-card px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}

export { EXAMPLE_QUERIES };
