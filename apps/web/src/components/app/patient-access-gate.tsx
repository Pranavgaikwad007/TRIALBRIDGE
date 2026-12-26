'use client';

import { KeyRound, ShieldAlert, UserRoundPlus } from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Client-side route protection for the patient workspace.
 *
 * Patient information lives only behind the `/app` routes, and every patient
 * route is wrapped so it cannot render patient data until a patient-data key is
 * connected. The session lives in `sessionStorage`, so this guard must run on
 * the client: it renders a neutral skeleton until the first client effect so the
 * server and client markup agree during hydration.
 */
export function PatientAccessGate({
  children,
  requireProfile = true,
}: {
  children: React.ReactNode;
  /** When true, also require an active patient profile (not just a key). */
  requireProfile?: boolean;
}) {
  const { isConnected, hasProfile } = usePatientSession();
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="space-y-4" aria-busy="true" aria-live="polite">
        <span className="sr-only">Checking patient access…</span>
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (!isConnected) {
    return (
      <GuardMessage
        icon={KeyRound}
        eyebrow="Patient access required"
        title="Connect patient access to continue"
        description="This workspace shows information you provide about yourself. Add your patient-data access key in Settings to open it. Nothing is displayed until access is connected."
        action={
          <Button asChild>
            <Link href="/app/settings">Go to Settings</Link>
          </Button>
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
        description="Matching, saved results and your medical workspace all relate to a patient profile. Create one to get started — you can edit it at any time."
        action={
          <div className="flex flex-wrap gap-2">
            <Button asChild>
              <Link href="/app/profile/onboarding">Build a profile</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/app/settings">I already have a profile</Link>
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
