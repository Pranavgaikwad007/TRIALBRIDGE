'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

import { TooltipProvider } from '@/components/ui/tooltip';
import { ApiError } from '@/lib/api/client';
import { LocaleProvider } from '@/lib/i18n';

/**
 * Client-side providers.
 *
 * TanStack Query owns all server state. Retries are conservative (a single
 * retry) so a genuinely unavailable backend surfaces an error state quickly
 * rather than spinning. Authentication/authorisation errors (401/403) are
 * never retried.
 */
export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: (failureCount, error) => {
              if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
                return false;
              }
              return failureCount < 1;
            },
            refetchOnWindowFocus: false,
            staleTime: 30_000,
          },
          mutations: {
            retry: 0,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <LocaleProvider><TooltipProvider delayDuration={200}>{children}</TooltipProvider></LocaleProvider>
    </QueryClientProvider>
  );
}
