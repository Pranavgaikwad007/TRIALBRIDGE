'use client';

import { Loader2, LogIn } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import * as React from 'react';
import { useQueryClient } from '@tanstack/react-query';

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
    <div className="container flex max-w-md flex-col gap-6 py-12 lg:py-16">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-xl">
            <LogIn className="size-5 text-primary" aria-hidden="true" />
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
              />
            </div>

            {error ? (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            ) : null}

            <Button type="submit" className="w-full" disabled={pending}>
              {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              Sign in
            </Button>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 text-sm text-muted-foreground">
              <Link href="/reset-password" className="underline-offset-4 hover:text-foreground hover:underline">
                Forgot password?
              </Link>
              <Link href="/register" className="text-primary underline-offset-4 hover:underline">
                Create account
              </Link>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
