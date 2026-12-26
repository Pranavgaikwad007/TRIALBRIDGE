'use client';

import { useQueryClient } from '@tanstack/react-query';
import { Loader2, LogIn, ShieldCheck } from 'lucide-react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { loginAccount } from '@/lib/api/auth-endpoints';
import { ApiError } from '@/lib/api/client';
import { AUTH_QUERY_KEY } from '@/lib/hooks/use-auth';

export default function LoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [email, setEmail] = React.useState('');
  const [password, setPassword] = React.useState('');
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      const result = await loginAccount({ email, password });
      queryClient.setQueryData(AUTH_QUERY_KEY, result.user);
      router.push('/app/account');
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Could not sign in right now. Please try again.',
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="bg-gradient-to-b from-royal-soft/60 via-background to-background py-12 lg:py-20">
      <div className="container grid max-w-5xl items-stretch gap-8 lg:grid-cols-[0.95fr_1.05fr]">
        {/* Editorial side visual */}
        <div className="relative hidden overflow-hidden rounded-3xl bg-[#10329E] p-10 text-white shadow-raised lg:flex lg:flex-col lg:justify-between">
          <Image
            src="/images/feature-meadow.jpg"
            alt=""
            fill
            sizes="50vw"
            className="object-cover object-bottom opacity-90"
          />
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-b from-[#0E2C90]/95 via-[#133AB0]/75 to-[#153114]/70"
          />
          <div className="relative z-10 space-y-4">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-3.5 py-1 text-xs font-medium backdrop-blur-md">
              <ShieldCheck className="size-3.5 text-emerald-300" aria-hidden="true" />
              Secure Workspace
            </span>
            <h2 className="font-serif text-4xl font-normal leading-[1.12] tracking-[-0.02em]">
              Welcome back to <span className="italic text-sky-100">TrialBridge.</span>
            </h2>
            <p className="max-w-sm text-sm leading-relaxed text-white/80">
              Access your saved clinical trials, structured medical profile, and explainable
              three-state eligibility comparisons.
            </p>
          </div>
          <p className="relative z-10 text-xs text-white/75">
            Sessions use secure HttpOnly cookies. No long-lived tokens are stored in browser
            localStorage.
          </p>
        </div>

        {/* Sign-in form */}
        <Card className="flex flex-col justify-center rounded-3xl border-border p-2 shadow-raised sm:p-4">
          <CardHeader className="space-y-2">
            <CardTitle className="flex items-center gap-2.5 font-serif text-3xl font-normal text-royal-night">
              <span className="inline-flex size-10 items-center justify-center rounded-xl bg-royal-soft text-royal">
                <LogIn className="size-5" aria-hidden="true" />
              </span>
              Sign in to TrialBridge
            </CardTitle>
            <CardDescription>
              Your session uses secure, HttpOnly cookies. No long-lived tokens are stored in browser
              localStorage.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="login-email">Email</Label>
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-11"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="login-password">Password</Label>
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-11"
                />
              </div>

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
                Sign in
              </Button>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 text-sm text-muted-foreground">
                <Link
                  href="/reset-password"
                  className="underline-offset-4 hover:text-royal-night hover:underline"
                >
                  Forgot password?
                </Link>
                <Link href="/register" className="font-medium text-royal underline-offset-4 hover:underline">
                  Create account
                </Link>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
