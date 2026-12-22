'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, LogOut, ShieldAlert, ShieldCheck, Trash2 } from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { PageHeader } from '@/components/common/page-header';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { Textarea } from '@/components/ui/textarea';
import {
  type ConsentPurpose,
  changePassword,
  getConsentStates,
  listDeletionRequests,
  listSessions,
  requestAccountDeletion,
  revokeSession,
  updateConsent,
} from '@/lib/api/auth-endpoints';
import { ApiError } from '@/lib/api/client';
import { useAuth } from '@/lib/hooks/use-auth';
import { formatDateTime, humanizeEnum } from '@/lib/utils';

export default function AccountPrivacyPage() {
  const { user, isLoading, signOut } = useAuth();
  const queryClient = useQueryClient();

  const [currentPassword, setCurrentPassword] = React.useState('');
  const [newPassword, setNewPassword] = React.useState('');
  const [pwMessage, setPwMessage] = React.useState<string | null>(null);
  const [pwError, setPwError] = React.useState<string | null>(null);
  const [deleteReason, setDeleteReason] = React.useState('');

  const sessionsQuery = useQuery({
    queryKey: ['auth', 'sessions'],
    queryFn: ({ signal }) => listSessions(signal),
    enabled: Boolean(user),
  });

  const consentQuery = useQuery({
    queryKey: ['auth', 'consent'],
    queryFn: ({ signal }) => getConsentStates(signal),
    enabled: Boolean(user),
  });

  const deletionsQuery = useQuery({
    queryKey: ['auth', 'deletions'],
    queryFn: ({ signal }) => listDeletionRequests(signal),
    enabled: Boolean(user),
  });

  const consentMutation = useMutation({
    mutationFn: (vars: { purpose: ConsentPurpose; granted: boolean }) => updateConsent(vars),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'consent'] });
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (sessionId: string) => revokeSession(sessionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'sessions'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (reason?: string) => requestAccountDeletion(reason),
    onSuccess: () => {
      setDeleteReason('');
      queryClient.invalidateQueries({ queryKey: ['auth', 'deletions'] });
    },
  });

  async function handlePasswordChange(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPwError(null);
    setPwMessage(null);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPwMessage('Password updated. Other active sessions have been revoked.');
      setCurrentPassword('');
      setNewPassword('');
      queryClient.invalidateQueries({ queryKey: ['auth', 'sessions'] });
    } catch (err) {
      setPwError(err instanceof ApiError ? err.detail : 'Could not update password.');
    }
  }

  if (isLoading) {
    return <p className="py-12 text-sm text-muted-foreground">Checking session…</p>;
  }

  if (!user) {
    return (
      <Card className="mx-auto my-12 max-w-md">
        <CardHeader>
          <CardTitle>Sign in required</CardTitle>
          <CardDescription>
            Sign in to manage your account, active sessions, consent choices, and privacy settings.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex gap-3">
          <Button asChild>
            <Link href="/login">Sign in</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/register">Create account</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-8 py-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader
          eyebrow="Account & Privacy"
          title={user.display_name || user.email}
          description={<p>Manage your security settings, consent preferences, and active sessions.</p>}
        />
        <Button variant="outline" onClick={() => void signOut()}>
          <LogOut className="size-4" aria-hidden="true" />
          Sign out
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Account details</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground">Email</p>
            <p className="text-sm font-medium">{user.email}</p>
          </div>
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground">Role</p>
            <Badge variant="outline">{humanizeEnum(user.role)}</Badge>
          </div>
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground">Email verification</p>
            <Badge variant={user.email_verified ? 'match' : 'unknown'}>
              {user.email_verified ? 'Verified' : 'Pending verification'}
            </Badge>
          </div>
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground">Privacy policy</p>
            <Link href="/privacy" className="text-sm text-primary underline-offset-4 hover:underline">
              Review Privacy &amp; Safety Notice
            </Link>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
            Consent preferences
          </CardTitle>
          <CardDescription>
            Each purpose is independent. Withdrawing medical processing or research-sharing consent
            immediately stops new matching runs or researcher access grants.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {(consentQuery.data ?? []).map((item) => (
            <div
              key={item.purpose}
              className="flex flex-wrap items-start justify-between gap-4 rounded-md border border-border p-4"
            >
              <div className="max-w-2xl space-y-1">
                <p className="text-sm font-semibold">{humanizeEnum(item.purpose)}</p>
                <p className="text-xs text-muted-foreground">{item.explanation}</p>
                <p className="text-xs text-muted-foreground">
                  <strong>If withdrawn:</strong> {item.withdrawal_effect}
                </p>
                {item.recorded_at ? (
                  <p className="text-[0.7rem] text-muted-foreground">
                    Version {item.version} · Last recorded {formatDateTime(item.recorded_at)}
                  </p>
                ) : null}
              </div>
              <Switch
                checked={item.granted}
                aria-label={`Toggle ${humanizeEnum(item.purpose)}`}
                disabled={consentMutation.isPending}
                onCheckedChange={(checked) =>
                  consentMutation.mutate({ purpose: item.purpose, granted: checked })
                }
              />
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="size-4 text-primary" aria-hidden="true" />
              Change password
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handlePasswordChange} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="acct-cur-pw">Current password</Label>
                <Input
                  id="acct-cur-pw"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="acct-new-pw">New password</Label>
                <Input
                  id="acct-new-pw"
                  type="password"
                  required
                  minLength={10}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              {pwError ? (
                <p role="alert" className="text-xs text-destructive">
                  {pwError}
                </p>
              ) : null}
              {pwMessage ? <p className="text-xs text-match-foreground">{pwMessage}</p> : null}
              <Button type="submit">Update password</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Active sessions</CardTitle>
            <CardDescription>Revoke any session you no longer recognize.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {(sessionsQuery.data ?? []).map((sess) => (
              <div
                key={sess.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border p-3 text-xs"
              >
                <div className="space-y-0.5">
                  <p className="font-medium text-foreground">
                    {sess.user_agent_summary || 'Browser session'}
                    {sess.is_current ? ' (current)' : ''}
                  </p>
                  <p className="text-muted-foreground">
                    Issued {formatDateTime(sess.issued_at)}
                    {sess.revoked_at ? ` · Revoked` : ''}
                  </p>
                </div>
                {!sess.revoked_at && !sess.is_current ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => revokeMutation.mutate(sess.id)}
                  >
                    Revoke
                  </Button>
                ) : null}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card className="border-destructive/30">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base text-destructive">
            <Trash2 className="size-4" aria-hidden="true" />
            Request account deletion
          </CardTitle>
          <CardDescription>
            Controlled deletion workflow: records subject to legal audit or retention obligations
            are retained in de-identified form.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="delete-reason">Reason (optional)</Label>
            <Textarea
              id="delete-reason"
              value={deleteReason}
              onChange={(e) => setDeleteReason(e.target.value)}
              placeholder="Optional note about your request"
            />
          </div>
          <Button
            variant="destructive"
            disabled={deleteMutation.isPending}
            onClick={() => deleteMutation.mutate(deleteReason.trim() || undefined)}
          >
            <ShieldAlert className="size-4" aria-hidden="true" />
            Submit deletion request
          </Button>
          {(deletionsQuery.data ?? []).length > 0 ? (
            <ul className="space-y-2 pt-2 text-xs text-muted-foreground">
              {deletionsQuery.data?.map((req) => (
                <li key={req.id} className="rounded-md border border-border p-3">
                  <strong>{humanizeEnum(req.status)}</strong> · Requested{' '}
                  {formatDateTime(req.created_at)}
                  <p className="mt-1">{req.retention_note}</p>
                </li>
              ))}
            </ul>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
