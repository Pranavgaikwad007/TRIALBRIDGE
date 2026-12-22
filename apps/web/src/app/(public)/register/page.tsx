'use client';

import { Loader2, ShieldCheck } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import * as React from 'react';
import { useQueryClient } from '@tanstack/react-query';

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
    <div className="container flex max-w-lg flex-col gap-6 py-12 lg:py-16">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-xl">
            <ShieldCheck className="size-5 text-primary" aria-hidden="true" />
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
              />
              <p className="text-xs text-muted-foreground">
                At least 10 characters with both letters and numbers.
              </p>
            </div>

            <fieldset className="space-y-3 rounded-md border border-border bg-secondary/30 p-4">
              <legend className="px-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Independent consent choices
              </legend>

              <label className="flex items-start gap-2.5 text-sm">
                <Checkbox
                  checked={privacyAccepted}
                  onCheckedChange={(checked) => setPrivacyAccepted(Boolean(checked))}
                />
                <span>
                  I have read the{' '}
                  <Link href="/privacy" className="text-primary underline-offset-4 hover:underline">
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
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            ) : null}

            <Button type="submit" className="w-full" disabled={pending}>
              {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              Create account
            </Button>

            <p className="text-center text-sm text-muted-foreground">
              Already have an account?{' '}
              <Link href="/login" className="text-primary underline-offset-4 hover:underline">
                Sign in
              </Link>
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
