'use client';

import { KeyRound, LogIn, ShieldAlert, UserRoundPlus } from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useAuth } from '@/lib/hooks/use-auth';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Client-side access gate for the patient workspace (`/app/*`).
 *
 * Accepts either:
 *  - An authenticated user session backed by HttpOnly JWT cookies (`useAuth`), OR
 *  - A legacy/service-to-service `X-Patient-API-Key` stored in `sessionStorage`.
 *
 * All authorization and ownership checks remain strictly enforced server-side.
 * Renders a neutral skeleton until hydration completes so server and client
 * markup stay consistent.
 */
export function PatientAccessGate({
  children,
  requireProfile = true,
}: {
  children: React.ReactNode;
  /** When true, also require an active patient profile to be selected. */
  requireProfile?: boolean;
}) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { isConnected, hasProfile } = usePatientSession();
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted || (authLoading && !isConnected)) {
    return (
      <div className="space-y-4" aria-busy="true" aria-live="polite">
        <span className="sr-only">Checking session…</span>
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  const hasAccess = isAuthenticated || isConnected;

  if (!hasAccess) {
    return (
      <GuardMessage
        icon={LogIn}
        eyebrow="Sign in required"
        title="Sign in to access your patient workspace"
        description="Sign in with your TrialBridge account to build a profile, save evaluations, and compare your information against published clinical trial criteria. Service callers may alternatively connect a scoped patient-data key in Settings."
        action={
          <div className="flex flex-wrap items-center gap-2.5">
            <Button asChild variant="dark" className="rounded-full px-6">
              <Link href="/login">
                <LogIn className="size-4" aria-hidden="true" />
                Sign in
              </Link>
            </Button>
            <Button asChild variant="outline" className="rounded-full px-6">
              <Link href="/register">Create account</Link>
            </Button>
            <Button asChild variant="ghost" size="sm" className="rounded-full text-muted-foreground">
              <Link href="/app/settings">
                <KeyRound className="size-3.5" aria-hidden="true" />
                Use API key
              </Link>
            </Button>
          </div>
        }
      />
    );
  }

  if (requireProfile && !hasProfile) {
    return (
      <GuardMessage
        icon={UserRoundPlus}
        eyebrow="No profile selected"
        title="Build a patient profile to continue"
        description="Matching, saved results, and your medical workspace all relate to a patient profile. Create one to get started — you can update it at any time."
        action={
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="dark" className="rounded-full px-6">
              <Link href="/app/profile/onboarding">Build a profile</Link>
            </Button>
            <Button asChild variant="outline" className="rounded-full px-6">
              <Link href="/app/settings">Select existing profile ID</Link>
            </Button>
          </div>
        }
      />
    );
  }

  return <>{children}</>;
}

function GuardMessage({
  icon: Icon,
  eyebrow,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string; 'aria-hidden'?: boolean | 'true' | 'false' }>;
  eyebrow: string;
  title: string;
  description: string;
  action: React.ReactNode;
}) {
  return (
    <Card className="mx-auto max-w-xl rounded-3xl border-border bg-white shadow-raised">
      <CardContent className="flex flex-col items-start gap-5 p-8 sm:p-10">
        <span className="grid size-12 place-items-center rounded-2xl bg-royal-soft text-royal">
          <Icon className="size-5" aria-hidden="true" />
        </span>
        <div className="space-y-2">
          <p className="inline-flex items-center gap-2 rounded-full border border-border bg-secondary/50 px-3 py-0.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-royal">
            {eyebrow}
          </p>
          <h1 className="font-serif text-2xl font-normal tracking-[-0.015em] text-royal-night sm:text-3xl">
            {title}
          </h1>
          <p className="text-sm leading-relaxed text-muted-foreground">{description}</p>
        </div>
        {action}
        <p className="flex items-start gap-2 rounded-xl border border-border bg-[#F8FAFE] p-3 text-xs leading-relaxed text-muted-foreground">
          <ShieldAlert className="mt-0.5 size-3.5 shrink-0 text-turquoise" aria-hidden="true" />
          <span>
            Development build — use synthetic information only. TrialBridge is not a diagnosis tool
            and does not determine clinical trial eligibility.
          </span>
        </p>
      </CardContent>
    </Card>
  );
}
