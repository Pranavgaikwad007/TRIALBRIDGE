'use client';

import { KeyRound, LogOut, ShieldAlert, ShieldCheck } from 'lucide-react';
import Link from 'next/link';
import * as React from 'react';

import { PageHeader, Section } from '@/components/common/page-header';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { usePatientSession } from '@/lib/hooks/use-session';

/**
 * Patient access settings.
 *
 * The backend protects patient-data routes with an `X-Patient-API-Key` scope.
 * This screen is where the person connects that key and selects the profile
 * their workspace should show. It is a *development scaffold*: the backend has
 * no per-user identity yet, so this key is not real authentication.
 */
export function SettingsView() {
  const { apiKey, patientId, isConnected, hasProfile, connect, disconnect } = usePatientSession();

  const [keyInput, setKeyInput] = React.useState('');
  const [idInput, setIdInput] = React.useState('');
  const [saved, setSaved] = React.useState(false);

  React.useEffect(() => {
    setIdInput(patientId ?? '');
  }, [patientId]);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextKey = keyInput.trim() || apiKey || null;
    connect({ apiKey: nextKey, patientId: idInput.trim() || null });
    setKeyInput('');
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2500);
  }

  function handleDisconnect() {
    disconnect();
    setKeyInput('');
    setIdInput('');
  }

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <PageHeader
        eyebrow="Settings"
        title="Patient access"
        description="TrialBridge keeps your information behind a patient-data key. The key is held only in this browser tab and is cleared when the tab closes."
      />

      <Alert variant="warning">
        <ShieldAlert aria-hidden="true" />
        <AlertTitle>Development build — not real authentication</AlertTitle>
        <AlertDescription>
          The backend does not yet issue per-user credentials, so this key is a development
          scaffold rather than a secure sign-in. Do not enter real patient information.
        </AlertDescription>
      </Alert>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="size-4 text-primary" aria-hidden="true" />
            {isConnected ? 'Access connected' : 'Connect patient access'}
          </CardTitle>
          <CardDescription>
            {isConnected
              ? 'Your patient-data key is active for this tab. You can change the selected profile or disconnect below.'
              : 'Enter the patient-data key issued for your workspace to open the patient areas.'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-5">
            <div>
              <Label htmlFor="api-key">Patient-data key</Label>
              <Input
                id="api-key"
                type="password"
                autoComplete="off"
                className="mt-1.5"
                placeholder={isConnected ? '•••••••• (leave blank to keep current key)' : 'Paste your patient-data key'}
                value={keyInput}
                onChange={(event) => setKeyInput(event.target.value)}
              />
              <p className="mt-1.5 text-xs text-muted-foreground">
                Stored in <code className="font-mono">sessionStorage</code> for this tab only. It is
                never written to the URL or to logs.
              </p>
            </div>

            <div>
              <Label htmlFor="patient-id">Patient profile id (optional)</Label>
              <Input
                id="patient-id"
                autoComplete="off"
                className="mt-1.5"
                placeholder="e.g. 3f1c9e2a-…"
                value={idInput}
                onChange={(event) => setIdInput(event.target.value)}
              />
              <p className="mt-1.5 text-xs text-muted-foreground">
                Identifies which profile the workspace shows. You can get one by building a profile.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" disabled={!keyInput.trim() && !isConnected}>
                <ShieldCheck aria-hidden="true" />
                {isConnected ? 'Update access' : 'Connect'}
              </Button>
              {saved ? (
                <span role="status" className="text-sm text-match-foreground">
                  Saved for this tab.
                </span>
              ) : null}
            </div>
          </form>
        </CardContent>
      </Card>

      {isConnected ? (
        <Section title="Current session">
          <Card>
            <CardContent className="space-y-4 p-6">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="match">Patient access connected</Badge>
                <Badge variant={hasProfile ? 'secondary' : 'unknown'}>
                  {hasProfile ? 'Profile selected' : 'No profile selected'}
                </Badge>
              </div>
              <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                <div className="flex items-baseline justify-between gap-3 border-b border-border/60 py-1.5">
                  <dt className="text-xs text-muted-foreground">Key</dt>
                  <dd className="font-mono text-xs text-foreground">••••••••{apiKey?.slice(-4)}</dd>
                </div>
                <div className="flex items-baseline justify-between gap-3 border-b border-border/60 py-1.5">
                  <dt className="text-xs text-muted-foreground">Profile id</dt>
                  <dd className="font-mono text-xs text-foreground">{patientId ?? 'Not selected'}</dd>
                </div>
              </dl>

              <div className="flex flex-wrap gap-2">
                {hasProfile ? (
                  <Button asChild variant="outline">
                    <Link href="/app/profile">Open profile</Link>
                  </Button>
                ) : (
                  <Button asChild>
                    <Link href="/app/profile/onboarding">Build a profile</Link>
                  </Button>
                )}
                <Button variant="destructive" onClick={handleDisconnect}>
                  <LogOut aria-hidden="true" />
                  Disconnect
                </Button>
              </div>
            </CardContent>
          </Card>
        </Section>
      ) : null}

      <p className="text-xs leading-relaxed text-muted-foreground">
        Disconnecting clears the key and the selected profile from this tab only. Your profile data
        on the backend is not deleted.
      </p>
    </div>
  );
}
