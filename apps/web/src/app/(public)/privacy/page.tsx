import { Cookie, Eye, KeyRound, Lock, ShieldCheck, TriangleAlert, UserCheck } from 'lucide-react';
import type { Metadata } from 'next';

import { SafetyDisclaimer, SyntheticDataNotice } from '@/components/common/notices';
import { PageHeader } from '@/components/common/page-header';
import { Card, CardContent } from '@/components/ui/card';

export const metadata: Metadata = {
  title: 'Privacy & safety',
  description:
    'How TrialBridge handles information, what stays on your device, and the limits of this development build.',
};

export default function PrivacyPage() {
  return (
    <div className="container max-w-4xl space-y-14 py-14 lg:py-20">
      <PageHeader
        eyebrow="Privacy & safety"
        title="What we collect, where it lives, and what we will never claim"
        description={
          <p>
            TrialBridge is designed to collect as little as possible. This page explains plainly what
            happens to your information and where the current build’s limits are.
          </p>
        }
      />

      <SyntheticDataNotice />

      <section className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardContent className="space-y-2.5 p-6">
            <span className="flex size-9 items-center justify-center rounded-lg bg-primary-muted text-primary">
              <UserCheck className="size-5" aria-hidden="true" />
            </span>
            <h2 className="text-base font-semibold text-foreground">Only what you choose to add</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              Your profile is built from answers you provide. Optional questions can be left blank,
              and a blank answer is recorded as <em>not asked / not answered</em> — never as a
              negative medical history.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2.5 p-6">
            <span className="flex size-9 items-center justify-center rounded-lg bg-primary-muted text-primary">
              <Eye className="size-5" aria-hidden="true" />
            </span>
            <h2 className="text-base font-semibold text-foreground">Every detail has a source</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              Each piece of information records where it came from, so you can tell what is
              patient-reported, what came from a record, and what is still unknown.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2.5 p-6">
            <span className="flex size-9 items-center justify-center rounded-lg bg-primary-muted text-primary">
              <Cookie className="size-5" aria-hidden="true" />
            </span>
            <h2 className="text-base font-semibold text-foreground">What stays on your device</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              Saved trials, recent searches and recently viewed studies are stored in your browser
              only. No analytics or advertising trackers are used in this build.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2.5 p-6">
            <span className="flex size-9 items-center justify-center rounded-lg bg-primary-muted text-primary">
              <Lock className="size-5" aria-hidden="true" />
            </span>
            <h2 className="text-base font-semibold text-foreground">Minimal identifiers</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              We ask for the information needed to compare against trial criteria — not for
              unnecessary personally identifiable information. Avoid entering names or contact
              details into free-text fields.
            </p>
          </CardContent>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
          <KeyRound className="size-6 text-primary" aria-hidden="true" />
          Access to patient information
        </h2>
        <div className="space-y-3 text-sm leading-relaxed text-muted-foreground">
          <p>
            Patient information is held on the TrialBridge backend behind a separate patient-data
            access key, distinct from administrative access. The key is stored in your browser’s
            session storage and clears when the tab is closed.
          </p>
          <p className="font-medium text-foreground">
            Important limitation: this build has no verified user accounts or per-person
            authorisation yet. The access key is a development safeguard, not a substitute for real
            authentication, and it must not be used with real patient information.
          </p>
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
          <ShieldCheck className="size-6 text-accent" aria-hidden="true" />
          What we will never claim
        </h2>
        <ul className="space-y-2 text-sm leading-relaxed text-muted-foreground">
          <li>• That a result guarantees access to a trial.</li>
          <li>• That a comparison is a medical outcome, a diagnosis, or a treatment recommendation.</li>
          <li>• That a person is clinically eligible or ineligible.</li>
          <li>• That a percentage represents a probability of eligibility.</li>
          <li>• That a registry recruitment status confirms availability at any specific hospital.</li>
        </ul>
        <SafetyDisclaimer />
      </section>

      <section className="space-y-3">
        <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
          <TriangleAlert className="size-6 text-unknown" aria-hidden="true" />
          Report a concern
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          If you believe information shown here is inaccurate or unsafe, use the official registry
          link on the trial page to check the source, and raise the issue with the platform
          maintainers before acting on it.
        </p>
      </section>
    </div>
  );
}
