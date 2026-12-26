'use client';

import { useQueryClient } from '@tanstack/react-query';
import { Loader2, ShieldCheck } from 'lucide-react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { registerAccount } from '@/lib/api/auth-endpoints';
import { ApiError } from '@/lib/api/client';
import { AUTH_QUERY_KEY } from '@/lib/hooks/use-auth';

export default function RegisterPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [displayName, setDisplayName] = React.useState('');
  const [email, setEmail] = React.useState('');
  const [password, setPassword] = React.useState('');
  const [privacyAccepted, setPrivacyAccepted] = React.useState(false);
  const [termsAccepted, setTermsAccepted] = React.useState(false);
  const [medicalConsent, setMedicalConsent] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      const result = await registerAccount({
        email,
        password,
        display_name: displayName.trim() || undefined,
        privacy_policy_accepted: privacyAccepted,
        terms_accepted: termsAccepted,
        medical_data_processing_consent: medicalConsent,
      });
      queryClient.setQueryData(AUTH_QUERY_KEY, result.user);
      router.push('/app/account');
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Could not create your account right now. Please try again.',
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="bg-gradient-to-b from-royal-soft/60 via-background to-background py-12 lg:py-20">
      <div className="container grid max-w-5xl items-stretch gap-8 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="relative hidden overflow-hidden rounded-3xl bg-[#10329E] p-10 text-white shadow-raised lg:flex lg:flex-col lg:justify-between">
          <Image
            src="/images/feature-meadow.jpg"
            alt=""
            fill
            sizes="45vw"
            className="object-cover object-bottom opacity-90"
          />
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-b from-[#0E2C90]/95 via-[#133AB0]/75 to-[#153114]/70"
          />
          <div className="relative z-10 space-y-4">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-3.5 py-1 text-xs font-medium backdrop-blur-md">
              <ShieldCheck className="size-3.5 text-emerald-300" aria-hidden="true" />
              Consent-First Privacy
            </span>
            <h2 className="font-serif text-4xl font-normal leading-[1.12] tracking-[-0.02em]">
              Start exploring <span className="italic text-sky-100">with clarity.</span>
            </h2>
            <p className="max-w-sm text-sm leading-relaxed text-white/80">
              Consent choices are kept separate so you decide exactly what you agree to and can
              withdraw any consent at any time.
            </p>
          </div>
          <p className="relative z-10 text-xs text-white/75">
            Development build — use synthetic profiles only; never submit real patient information.
          </p>
        </div>

        <Card className="rounded-3xl border-border p-2 shadow-raised sm:p-4">
          <CardHeader className="space-y-2">
            <CardTitle className="flex items-center gap-2.5 font-serif text-3xl font-normal text-royal-night">
              <span className="inline-flex size-10 items-center justify-center rounded-xl bg-royal-soft text-royal">
                <ShieldCheck className="size-5" aria-hidden="true" />
              </span>
              Create your TrialBridge account
            </CardTitle>
            <CardDescription>
              Consent choices are kept separate so you can choose exactly what you agree to and
              withdraw any consent at any time.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="reg-name">Display name (optional)</Label>
                <Input
                  id="reg-name"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  autoComplete="name"
                  placeholder="How you prefer to be greeted"
                  className="h-11"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-email">Email</Label>
                <Input
                  id="reg-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-11"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-password">Password</Label>
                <Input
                  id="reg-password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={10}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-11"
                />
                <p className="text-xs text-muted-foreground">
                  At least 10 characters with both letters and numbers.
                </p>
              </div>

              <fieldset className="space-y-3 rounded-2xl border border-border bg-[#F8FAFE] p-4">
                <legend className="px-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                  Independent consent choices
                </legend>

                <label className="flex items-start gap-2.5 text-sm">
                  <Checkbox
                    checked={privacyAccepted}
                    onCheckedChange={(checked) => setPrivacyAccepted(Boolean(checked))}
                  />
                  <span>
                    I have read the{' '}
                    <Link href="/privacy" className="text-royal underline-offset-4 hover:underline">
                      Privacy &amp; Safety Notice
                    </Link>{' '}
                    explaining how account information is collected and protected.
                  </span>
                </label>

                <label className="flex items-start gap-2.5 text-sm">
                  <Checkbox
                    checked={termsAccepted}
                    onCheckedChange={(checked) => setTermsAccepted(Boolean(checked))}
                  />
                  <span>
                    I understand TrialBridge provides informational discovery only, not medical
                    diagnosis or eligibility decisions.
                  </span>
                </label>

                <label className="flex items-start gap-2.5 text-sm">
                  <Checkbox
                    checked={medicalConsent}
                    onCheckedChange={(checked) => setMedicalConsent(Boolean(checked))}
                  />
                  <span>
                    (Optional) I consent to processing my structured profile facts to compare them
                    against published trial eligibility criteria.
                  </span>
                </label>
              </fieldset>

              {error ? (
                <p role="alert" className="rounded-xl bg-destructive/10 px-3.5 py-2 text-sm text-destructive">
                  {error}
                </p>
              ) : null}

              <Button
                type="submit"
                variant="dark"
                size="lg"
                className="h-11 w-full rounded-full"
                disabled={pending}
              >
                {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                Create account
              </Button>

              <p className="pt-1 text-center text-sm text-muted-foreground">
                Already have an account?{' '}
                <Link href="/login" className="font-medium text-royal underline-offset-4 hover:underline">
                  Sign in
                </Link>
              </p>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
