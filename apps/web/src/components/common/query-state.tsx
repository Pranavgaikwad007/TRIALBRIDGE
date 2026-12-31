'use client';

import { AlertCircle, LogIn, RefreshCw, type LucideIcon } from 'lucide-react';
import Link from 'next/link';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ApiError } from '@/lib/api/client';
import { cn } from '@/lib/utils';

/**
 * Consistent error presentation for any failed query.
 *
 * The message is derived from the backend's generic `detail` string only — no
 * patient information is ever surfaced. Authentication (401) and authorisation
 * (403) failures show accurate guidance matching cookie-based JWT auth.
 */
export function QueryErrorState({
  error,
  onRetry,
  className,
}: {
  error: unknown;
  onRetry?: () => void;
  className?: string;
}) {
  const apiError = error instanceof ApiError ? error : null;
  const isUnauthenticated = apiError?.status === 401;
  const isForbidden = apiError?.status === 403;

  return (
    <Alert variant="destructive" className={cn(className)}>
      <AlertCircle aria-hidden="true" />
      <AlertTitle>
        {isUnauthenticated
          ? 'Sign in required'
          : isForbidden
            ? 'Insufficient permissions'
            : apiError?.title ?? 'Something went wrong'}
      </AlertTitle>
      <AlertDescription>
        <p>
          {isUnauthenticated
            ? 'Please sign in with an authorised TrialBridge account to view this information.'
            : isForbidden
              ? apiError?.detail ||
                'Your account does not have permission to access this resource.'
              : apiError?.detail ??
                'The request could not be completed. Please try again in a moment.'}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {isUnauthenticated ? (
            <Button asChild variant="outline" size="sm">
              <Link href="/login">
                <LogIn aria-hidden="true" />
                Sign in
              </Link>
            </Button>
          ) : null}
          {onRetry ? (
            <Button variant="outline" size="sm" onClick={() => onRetry()}>
              <RefreshCw aria-hidden="true" />
              Try again
            </Button>
          ) : null}
        </div>
      </AlertDescription>
    </Alert>
  );
}

/** Empty-result presentation with an optional call to action. */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
}: {
  icon?: LucideIcon;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card px-6 py-14 text-center',
        className,
      )}
    >
      {Icon ? (
        <span className="mb-4 grid size-12 place-items-center rounded-full bg-secondary text-muted-foreground">
          <Icon className="size-6" aria-hidden="true" />
        </span>
      ) : null}
      <h3 className="text-base font-semibold text-foreground">{title}</h3>
      {description ? (
        <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{description}</p>
      ) : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

/** A simple list skeleton used while trial results load. */
export function ResultListSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="space-y-4" aria-hidden="true">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="rounded-lg border border-border bg-card p-5 shadow-card">
          <div className="flex flex-wrap gap-2">
            <Skeleton className="h-5 w-24 rounded-full" />
            <Skeleton className="h-5 w-20 rounded-full" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
          <Skeleton className="mt-4 h-5 w-3/4" />
          <Skeleton className="mt-2 h-4 w-full" />
          <Skeleton className="mt-2 h-4 w-5/6" />
          <div className="mt-4 flex gap-3">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-4 w-24" />
          </div>
        </div>
      ))}
    </div>
  );
}
