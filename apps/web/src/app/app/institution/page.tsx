'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Building2, CheckCircle2, MessageSquare, Plus } from 'lucide-react';
import { useState } from 'react';

import { PageHeader } from '@/components/common/page-header';
import { QueryErrorState } from '@/components/common/query-state';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { ApiError } from '@/lib/api/client';
import {
  createInstitutionSite,
  getMyInstitution,
  listInstitutionEnquiries,
  listInstitutionSites,
  registerInstitution,
  respondToInstitutionEnquiry,
  updateInstitutionEnquiryStatus,
  updateSiteAvailability,
} from '@/lib/api/institution-endpoints';
import { formatDateTime } from '@/lib/utils';

export default function InstitutionWorkspacePage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [city, setCity] = useState('');
  const [country, setCountry] = useState('India');
  const [regNumber, setRegNumber] = useState('');
  const [siteName, setSiteName] = useState('');
  const [siteCity, setSiteCity] = useState('');
  const [replyText, setReplyText] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<string | null>(null);

  const instQuery = useQuery({
    queryKey: ['institution', 'me'],
    queryFn: ({ signal }) => getMyInstitution(signal),
    retry: false,
  });

  const isVerified = instQuery.data?.verification_status === 'VERIFIED';

  const sitesQuery = useQuery({
    queryKey: ['institution', 'sites'],
    queryFn: ({ signal }) => listInstitutionSites(signal),
    enabled: Boolean(instQuery.data),
  });

  const enquiriesQuery = useQuery({
    queryKey: ['institution', 'enquiries'],
    queryFn: ({ signal }) => listInstitutionEnquiries(undefined, 1, signal),
    enabled: isVerified,
  });

  const registerMutation = useMutation({
    mutationFn: registerInstitution,
    onSuccess: () => {
      setFeedback('Institution registered. Status is PENDING_VERIFICATION.');
      queryClient.invalidateQueries({ queryKey: ['institution'] });
    },
  });

  const createSiteMutation = useMutation({
    mutationFn: createInstitutionSite,
    onSuccess: () => {
      setSiteName('');
      setSiteCity('');
      setFeedback('Research site created.');
      queryClient.invalidateQueries({ queryKey: ['institution', 'sites'] });
    },
  });

  const availabilityMutation = useMutation({
    mutationFn: ({ siteId, status }: { siteId: string; status: string }) =>
      updateSiteAvailability(siteId, {
        availability_status: status,
        verification_source: 'COORDINATOR_CONSOLE',
      }),
    onSuccess: () => {
      setFeedback('Site availability updated.');
      queryClient.invalidateQueries({ queryKey: ['institution', 'sites'] });
    },
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, newStatus }: { id: string; newStatus: string }) =>
      updateInstitutionEnquiryStatus(id, { new_status: newStatus }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['institution', 'enquiries'] });
    },
  });

  const respondMutation = useMutation({
    mutationFn: ({ id, message }: { id: string; message: string }) =>
      respondToInstitutionEnquiry(id, { message, visible_to_patient: true }),
    onSuccess: (_data, vars) => {
      setReplyText((prev) => ({ ...prev, [vars.id]: '' }));
      setFeedback('Response sent to patient.');
      queryClient.invalidateQueries({ queryKey: ['institution', 'enquiries'] });
    },
  });

  const notRegistered =
    instQuery.isError && instQuery.error instanceof ApiError && instQuery.error.status === 404;

  return (
    <div className="space-y-6 py-6">
      <PageHeader
        eyebrow="Clinical Research Network"
        title="Research Centre Workspace"
        description={
          <p>
            Manage your institution profile, site availability confirmations, and assigned patient
            enquiries. Access to patient enquiries requires administrator verification.
          </p>
        }
      />

      {feedback ? (
        <Alert>
          <CheckCircle2 aria-hidden="true" />
          <AlertTitle>Updated</AlertTitle>
          <AlertDescription>{feedback}</AlertDescription>
        </Alert>
      ) : null}

      {instQuery.isPending ? <Skeleton className="h-40 w-full" /> : null}

      {instQuery.isError && !notRegistered ? (
        <QueryErrorState error={instQuery.error} onRetry={() => instQuery.refetch()} />
      ) : null}

      {notRegistered ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Building2 className="size-4 text-primary" aria-hidden="true" />
              Register a research institution
            </CardTitle>
            <CardDescription>
              New institutions start as PENDING_VERIFICATION until reviewed by an administrator.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              className="grid gap-4 sm:grid-cols-2"
              onSubmit={(e) => {
                e.preventDefault();
                registerMutation.mutate({
                  name,
                  institution_type: 'HOSPITAL',
                  city,
                  country,
                  registration_number: regNumber || undefined,
                });
              }}
            >
              <div className="space-y-1.5">
                <Label htmlFor="inst-name">Institution name</Label>
                <Input id="inst-name" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="inst-reg">Registration number (optional)</Label>
                <Input id="inst-reg" value={regNumber} onChange={(e) => setRegNumber(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="inst-city">City</Label>
                <Input id="inst-city" value={city} onChange={(e) => setCity(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="inst-country">Country</Label>
                <Input
                  id="inst-country"
                  value={country}
                  onChange={(e) => setCountry(e.target.value)}
                  required
                />
              </div>
              <div className="sm:col-span-2">
                <Button type="submit" disabled={registerMutation.isPending}>
                  {registerMutation.isPending ? 'Registering...' : 'Register institution'}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {instQuery.data ? (
        <>
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-lg">{instQuery.data.name}</CardTitle>
                <Badge variant={isVerified ? 'default' : 'outline'}>
                  {instQuery.data.verification_status}
                </Badge>
              </div>
              <CardDescription>
                {instQuery.data.city}, {instQuery.data.country}
              </CardDescription>
            </CardHeader>
            {!isVerified ? (
              <CardContent>
                <Alert variant="warning">
                  <AlertTriangle aria-hidden="true" />
                  <AlertTitle>Restricted access</AlertTitle>
                  <AlertDescription>
                    Enquiry inbox and site availability updates are locked until your institution
                    status is VERIFIED by a TrialBridge administrator.
                  </AlertDescription>
                </Alert>
              </CardContent>
            ) : null}
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Plus className="size-4 text-primary" aria-hidden="true" />
                Research sites
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {isVerified ? (
                <form
                  className="flex flex-wrap items-end gap-3"
                  onSubmit={(e) => {
                    e.preventDefault();
                    createSiteMutation.mutate({
                      site_name: siteName,
                      city: siteCity || instQuery.data.city,
                      country: instQuery.data.country,
                    });
                  }}
                >
                  <div className="min-w-[200px] flex-1 space-y-1">
                    <Label htmlFor="site-name">New site name</Label>
                    <Input
                      id="site-name"
                      value={siteName}
                      onChange={(e) => setSiteName(e.target.value)}
                      required
                    />
                  </div>
                  <div className="min-w-[140px] space-y-1">
                    <Label htmlFor="site-city">City</Label>
                    <Input
                      id="site-city"
                      value={siteCity}
                      onChange={(e) => setSiteCity(e.target.value)}
                      placeholder={instQuery.data.city}
                    />
                  </div>
                  <Button type="submit" disabled={createSiteMutation.isPending}>
                    Add site
                  </Button>
                </form>
              ) : null}

              {sitesQuery.data?.map((site) => (
                <div
                  key={site.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border p-3 text-sm"
                >
                  <div>
                    <p className="font-medium">{site.site_name}</p>
                    <p className="text-xs text-muted-foreground">
                      {site.city}, {site.country} · ID: {site.id}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{site.availability_status}</Badge>
                    {isVerified ? (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            availabilityMutation.mutate({
                              siteId: site.id,
                              status: 'CONFIRMED_OPEN',
                            })
                          }
                        >
                          Confirm open
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            availabilityMutation.mutate({
                              siteId: site.id,
                              status: 'CLOSED',
                            })
                          }
                        >
                          Mark closed
                        </Button>
                      </>
                    ) : null}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {isVerified ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <MessageSquare className="size-4 text-primary" aria-hidden="true" />
                  Assigned patient enquiries
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {enquiriesQuery.isPending ? <Skeleton className="h-28 w-full" /> : null}
                {enquiriesQuery.isError ? (
                  <QueryErrorState
                    error={enquiriesQuery.error}
                    onRetry={() => enquiriesQuery.refetch()}
                  />
                ) : null}
                {enquiriesQuery.data && enquiriesQuery.data.items.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No enquiries assigned yet.</p>
                ) : null}
                {enquiriesQuery.data?.items.map((enq) => (
                  <div key={enq.id} className="space-y-3 rounded-md border border-border p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant="outline">{enq.status}</Badge>
                      <span className="text-xs text-muted-foreground">
                        {formatDateTime(enq.submitted_at)}
                      </span>
                    </div>
                    {enq.patient_message ? <p className="text-sm">{enq.patient_message}</p> : null}
                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          statusMutation.mutate({ id: enq.id, newStatus: 'RECEIVED_BY_CENTRE' })
                        }
                      >
                        Acknowledge
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => statusMutation.mutate({ id: enq.id, newStatus: 'CLOSED' })}
                      >
                        Close
                      </Button>
                    </div>
                    <div className="space-y-2 pt-1">
                      <Textarea
                        rows={2}
                        placeholder="Write a coordinator response..."
                        value={replyText[enq.id] ?? ''}
                        onChange={(e) =>
                          setReplyText((prev) => ({ ...prev, [enq.id]: e.target.value }))
                        }
                      />
                      <Button
                        size="sm"
                        disabled={!replyText[enq.id]?.trim() || respondMutation.isPending}
                        onClick={() =>
                          respondMutation.mutate({
                            id: enq.id,
                            message: replyText[enq.id]!.trim(),
                          })
                        }
                      >
                        Send response
                      </Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
