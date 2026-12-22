'use client';

import { KeyRound, Loader2 } from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { confirmPasswordReset, requestPasswordReset } from '@/lib/api/auth-endpoints';
import { ApiError } from '@/lib/api/client';

export default function ResetPasswordPage() {
  const [email, setEmail] = React.useState('');
  const [token, setToken] = React.useState('');
  const [newPassword, setNewPassword] = React.useState('');
  const [requestMsg, setRequestMsg] = React.useState<string | null>(null);
  const [confirmMsg, setConfirmMsg] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

  async function handleRequest(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setRequestMsg(null);
    setPending(true);
    try {
      const res = await requestPasswordReset(email);
      setRequestMsg(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to request password reset.');
    } finally {
      setPending(false);
    }
  }

  async function handleConfirm(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setConfirmMsg(null);
    setPending(true);
    try {
      await confirmPasswordReset({ token, new_password: newPassword });
      setConfirmMsg('Password updated. All previous sessions have been revoked.');
      setToken('');
      setNewPassword('');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to reset password.');
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="container grid max-w-3xl gap-6 py-12 md:grid-cols-2 lg:py-16">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <KeyRound className="size-5 text-primary" aria-hidden="true" />
            Request reset
          </CardTitle>
          <CardDescription>
            For your privacy, we never confirm whether an email address is registered.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleRequest} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="reset-email">Account email</Label>
              <Input
                id="reset-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={pending}>
              {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              Send instructions
            </Button>
            {requestMsg ? <p className="text-sm text-muted-foreground">{requestMsg}</p> : null}
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Confirm reset</CardTitle>
          <CardDescription>Enter the reset token and choose a new password.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleConfirm} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="reset-token">Reset token</Label>
              <Input
                id="reset-token"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="reset-new-password">New password</Label>
              <Input
                id="reset-new-password"
                type="password"
                required
                minLength={10}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={pending}>
              Update password
            </Button>
            {confirmMsg ? (
              <p className="text-sm text-match-foreground">
                {confirmMsg}{' '}
                <Link href="/login" className="underline">
                  Sign in
                </Link>
              </p>
            ) : null}
          </form>
        </CardContent>
      </Card>

      {error ? (
        <p role="alert" className="text-sm text-destructive md:col-span-2">
          {error}
        </p>
      ) : null}
    </div>
  );
}
