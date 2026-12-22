import Link from 'next/link';

import { cn } from '@/lib/utils';

/**
 * TrialBridge wordmark.
 *
 * The mark is an abstract bridge span between two pillars — a nod to
 * "Bridging patients and clinical research" without implying medical imagery.
 */
export function Logo({
  className,
  showWordmark = true,
}: {
  className?: string;
  showWordmark?: boolean;
}) {
  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <span
        aria-hidden="true"
        className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground"
      >
        <svg viewBox="0 0 24 24" fill="none" className="size-5" role="presentation">
          <path
            d="M3 16.5h18M6 16.5V9m12 7.5V9M6 9c2.4 0 4-1.4 6-3.5C14 7.6 15.6 9 18 9"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="4.5" r="1.4" fill="currentColor" />
        </svg>
      </span>
      {showWordmark ? (
        <span className="text-lg font-semibold tracking-tight text-foreground">
          Trial<span className="text-primary">Bridge</span>
        </span>
      ) : null}
    </span>
  );
}

/** Brand lockup that links home. Used in headers and the footer. */
export function LogoLink({ className }: { className?: string }) {
  return (
    <Link
      href="/"
      className={cn('rounded-md focus-visible:outline-none', className)}
      aria-label="TrialBridge home"
    >
      <Logo />
    </Link>
  );
}
