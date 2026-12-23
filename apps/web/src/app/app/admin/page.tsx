'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, ShieldCheck } from 'lucide-react';
import { useState } from 'react';

import { PageHeader } from '@/components/common/page-header';
import { QueryErrorState } from '@/components/common/query-state';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { apiRequest } from '@/lib/api/client';
import {
  adminInstitutionAction,
  adminListAuditEvents,
  adminListInstitutions,
  getAdminRegistryStatuses,
} from '@/lib/api/institution-endpoints';
import { formatDateTime } from '@/lib/utils';

interface OperationsOverview {
  api_status: string;
  database_status: string;
  redis_status: string;
  vector_store_provider: string;
  error_tracking_provider: string;
  worker: { status: string; age_seconds: number | null };
  metrics: { total_requests: number; http_5xx_total: number; error_rate: number };
  deployment: { environment: string; version: string; git_commit_sha: string };
}

export default function AdminOperationsPage() {
  const queryClient = useQueryClient();
  const [noteById, setNoteById] = useState<Record<string, string>>({});

  const institutionsQuery = useQuery({
    queryKey: ['admin', 'institutions'],
    queryFn: ({ signal }) => adminListInstitutions(undefined, signal),
    retry: false,
  });

  const auditQuery = useQuery({
    queryKey: ['admin', 'audit-events'],
    queryFn: ({ signal }) => adminListAuditEvents(30, signal),
    retry: false,
  });

  const registriesQuery = useQuery({
    queryKey: ['registries', 'status'],
    queryFn: ({ signal }) => getAdminRegistryStatuses(signal),
  });

  const opsQuery = useQuery({
    queryKey: ['admin', 'operations', 'overview'],
    queryFn: ({ signal }) =>
      apiRequest<OperationsOverview>('/api/v1/admin/operations/overview', { signal }),
    retry: false,
  });

  const actionMutation = useMutation({
    mutationFn: ({
      id,
      action,
      note,
    }: {
      id: string;
      action: 'verify' | 'reject' | 'suspend';
      note?: string;
    }) => adminInstitutionAction(id, action, note),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'institutions'] });
      queryClient.invalidateQueries({ queryKey: ['admin', 'audit-events'] });
    },
  });

  return (
    <div className="space-y-6 py-6">
      <PageHeader
        eyebrow="Platform Operations"
        title="Administrator Console"
        description={
          <p>
            Review institution verification applications, suspend non-compliant accounts, and
            monitor registries and audit events. Backend enforces ADMIN role on every request.
          </p>
        }
      />

      {opsQuery.data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>API & Database</CardDescription>
              <CardTitle className="text-lg">
                {opsQuery.data.api_status.toUpperCase()} / {opsQuery.data.database_status.toUpperCase()}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Env: {opsQuery.data.deployment.environment} · v{opsQuery.data.deployment.version}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Redis & Vector Store</CardDescription>
              <CardTitle className="text-lg">{opsQuery.data.redis_status}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Vector: {opsQuery.data.vector_store_provider}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Sync Worker Heartbeat</CardDescription>
              <CardTitle className="text-lg">{opsQuery.data.worker.status}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {opsQuery.data.worker.age_seconds !== null
                ? `Age: ${opsQuery.data.worker.age_seconds}s`
                : 'No heartbeat recorded'}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Requests & 5xx Rate</CardDescription>
              <CardTitle className="text-lg">{opsQuery.data.metrics.total_requests}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              5xx: {opsQuery.data.metrics.http_5xx_total} ({(opsQuery.data.metrics.error_rate * 100).toFixed(2)}%)
            </CardContent>
          </Card>
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
            Institution verification queue
          </CardTitle>
          <CardDescription>Verify, reject, or suspend registered institutions.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {institutionsQuery.isPending ? <Skeleton className="h-32 w-full" /> : null}
          {institutionsQuery.isError ? (
            <QueryErrorState
              error={institutionsQuery.error}
              onRetry={() => institutionsQuery.refetch()}
            />
          ) : null}
          {institutionsQuery.data && institutionsQuery.data.items.length === 0 ? (
            <p className="text-sm text-muted-foreground">No institutions registered.</p>
          ) : null}
          {institutionsQuery.data?.items.map((inst) => (
            <div key={inst.id} className="space-y-2 rounded-md border border-border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium">{inst.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {inst.city}, {inst.country} · {inst.institution_type}
                  </p>
                </div>
                <Badge variant="outline">{inst.verification_status}</Badge>
              </div>
              <Input
                placeholder="Review / compliance note (optional)"
                value={noteById[inst.id] ?? ''}
                onChange={(e) => setNoteById((prev) => ({ ...prev, [inst.id]: e.target.value }))}
              />
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  onClick={() =>
                    actionMutation.mutate({
                      id: inst.id,
                      action: 'verify',
                      note: noteById[inst.id],
                    })
                  }
                >
                  Verify
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    actionMutation.mutate({
                      id: inst.id,
                      action: 'reject',
                      note: noteById[inst.id],
                    })
                  }
                >
                  Reject
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    actionMutation.mutate({
                      id: inst.id,
                      action: 'suspend',
                      note: noteById[inst.id],
                    })
                  }
                >
                  Suspend
                </Button>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Activity className="size-4 text-primary" aria-hidden="true" />
              Registry integration status
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {registriesQuery.data?.map((reg) => (
              <div
                key={reg.code}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border p-2.5"
              >
                <div>
                  <p className="font-medium">{reg.display_name}</p>
                  <p className="text-xs text-muted-foreground">{reg.trial_count} trials</p>
                </div>
                <Badge variant="outline">{reg.integration_status}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent audit events</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {auditQuery.isError ? (
              <QueryErrorState error={auditQuery.error} onRetry={() => auditQuery.refetch()} />
            ) : null}
            {auditQuery.data?.map((ev) => (
              <div key={ev.id} className="rounded-md border border-border p-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{ev.action}</span>
                  <Badge variant="outline">{ev.outcome}</Badge>
                </div>
                <p className="text-muted-foreground">
                  {ev.resource_type} · {formatDateTime(ev.created_at)}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
