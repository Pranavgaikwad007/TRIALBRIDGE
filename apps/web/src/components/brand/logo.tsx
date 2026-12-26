import Link from 'next/link';

import { cn } from '@/lib/utils';

/**
 * TrialBridge brand lockup.
 *
 * The mark is a refined bridge span between two pillars — representing
 * "Bridging patients and clinical research" without implying medical advice.
 * Supports `default` (for light surfaces) and `inverted` (for royal blue / dark surfaces).
 */
export function Logo({
  className,
  showWordmark = true,
  inverted = false,
}: {
  className?: string;
  showWordmark?: boolean;
  inverted?: boolean;
}) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <span
        aria-hidden="true"
        className={cn(
          'grid size-9 shrink-0 place-items-center rounded-xl transition-transform duration-200',
          inverted
            ? 'bg-white/15 text-white ring-1 ring-white/30 backdrop-blur-sm'
            : 'bg-royal-night text-white shadow-sm',
        )}
      >
        <svg viewBox="0 0 24 24" fill="none" className="size-5" role="presentation">
          <path
            d="M3 16.5h18M6 16.5V9m12 7.5V9M6 9c2.4 0 4-1.4 6-3.5C14 7.6 15.6 9 18 9"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="4.5" r="1.5" fill="currentColor" />
        </svg>
      </span>
      {showWordmark ? (
        <span
          className={cn(
            'font-serif text-[21px] font-medium tracking-[-0.02em]',
            inverted ? 'text-white' : 'text-royal-night',
          )}
        >
          Trial<span className={inverted ? 'text-sky-200' : 'text-primary'}>Bridge</span>
        </span>
      ) : null}
    </span>
  );
}

/** Brand lockup that links home. Used in headers and the footer. */
export function LogoLink({
  className,
  inverted = false,
}: {
  className?: string;
  inverted?: boolean;
}) {
  return (
    <Link
      href="/"
      className={cn('rounded-md focus-visible:outline-none', className)}
      aria-label="TrialBridge home"
    >
      <Logo inverted={inverted} />
    </Link>
  );
}
