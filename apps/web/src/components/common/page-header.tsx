import { cn } from '@/lib/utils';

/** Standard editorial page title block used across public and workspace pages. */
export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between', className)}>
      <div className="space-y-2.5">
        {eyebrow ? (
          <p className="inline-flex items-center gap-2 rounded-full border border-border bg-white px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-royal shadow-sm">
            <span className="size-1.5 rounded-full bg-turquoise" aria-hidden="true" />
            {eyebrow}
          </p>
        ) : null}
        <h1 className="font-serif text-3xl font-normal leading-[1.12] tracking-[-0.02em] text-royal-night sm:text-4xl">
          {title}
        </h1>
        {description ? (
          <div className="max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-[15px]">
            {description}
          </div>
        ) : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </div>
  );
}

/** A titled content section with consistent vertical rhythm. */
export function Section({
  title,
  description,
  actions,
  children,
  className,
}: {
  title?: string;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn('space-y-4', className)}>
      {title ? (
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night">
              {title}
            </h2>
            {description ? (
              <p className="mt-1 text-sm text-muted-foreground">{description}</p>
            ) : null}
          </div>
          {actions}
        </div>
      ) : null}
      {children}
    </section>
  );
}
