'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MessageSquare, Send, ShieldCheck, XCircle } from 'lucide-react';
import { useState } from 'react';

import { PageHeader } from '@/components/common/page-header';
import { QueryErrorState } from '@/components/common/query-state';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import {
  getEnquiryMessages,
  listMyEnquiries,
  submitPatientEnquiry,
  withdrawPatientEnquiry,
} from '@/lib/api/institution-endpoints';
import { formatDateTime } from '@/lib/utils';

const WITHDRAWABLE = new Set(['SUBMITTED', 'RECEIVED_BY_CENTRE', 'UNDER_REVIEW']);

export default function PatientEnquiriesPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [profileId, setProfileId] = useState('');
  const [siteId, setSiteId] = useState('');
  const [trialId, setTrialId] = useState('');
  const [contactMethod, setContactMethod] = useState('EMAIL');
  const [message, setMessage] = useState('');
  const [consentGiven, setConsentGiven] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);

  const enquiriesQuery = useQuery({
    queryKey: ['enquiries', 'mine'],
    queryFn: ({ signal }) => listMyEnquiries(undefined, 1, signal),
  });

  const messagesQuery = useQuery({
    queryKey: ['enquiries', selectedId, 'messages'],
    queryFn: ({ signal }) => getEnquiryMessages(selectedId!, signal),
    enabled: Boolean(selectedId),
  });

  const submitMutation = useMutation({
    mutationFn: submitPatientEnquiry,
    onSuccess: (created) => {
      setFormError(null);
      setFormSuccess(`Enquiry submitted (status: ${created.status}).`);
      setMessage('');
      setConsentGiven(false);
      queryClient.invalidateQueries({ queryKey: ['enquiries', 'mine'] });
      setSelectedId(created.id);
    },
    onError: (err: Error) => {
      setFormSuccess(null);
      setFormError(err.message || 'Could not submit enquiry.');
    },
  });

  const withdrawMutation = useMutation({
    mutationFn: (id: string) => withdrawPatientEnquiry(id, 'Withdrawn by patient'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['enquiries', 'mine'] });
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    setFormSuccess(null);
    if (!consentGiven) {
      setFormError('Explicit consent is required before submitting an enquiry.');
      return;
    }
    if (!profileId.trim() || !siteId.trim()) {
      setFormError('Patient profile ID and verified research site ID are required.');
      return;
    }
    submitMutation.mutate({
      patient_profile_id: profileId.trim(),
      site_id: siteId.trim(),
      trial_id: trialId.trim() || null,
      preferred_contact_method: contactMethod,
      patient_message: message.trim() || null,
      consent_given: consentGiven,
      consent_scope: 'trial_enquiry',
      consent_purpose: 'initial_coordinator_contact',
    });
  }

  return (
    <div className="space-y-6 py-6">
      <PageHeader
        eyebrow="Consent-Based Contact"
        title="Research Centre Enquiries"
        description={
          <p>
            Submit an enquiry to a verified research site, track status updates, and review
            coordinator responses. Synthetic data only during the pilot.
          </p>
        }
      />

      <Alert>
        <ShieldCheck aria-hidden="true" />
        <AlertTitle>Consent and privacy safeguard</AlertTitle>
        <AlertDescription>
          Enquiries are sent only to verified research institutions and do not confirm clinical
          eligibility or open enrolment slots. You may withdraw an active enquiry at any time.
        </AlertDescription>
      </Alert>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Send className="size-4 text-primary" aria-hidden="true" />
            Submit a new enquiry
          </CardTitle>
          <CardDescription>
            Provide your patient profile ID and a verified research centre site ID.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="enq-profile-id">Patient profile ID</Label>
                <Input
                  id="enq-profile-id"
                  value={profileId}
                  onChange={(e) => setProfileId(e.target.value)}
                  placeholder="UUID from your profile"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="enq-site-id">Verified site ID</Label>
                <Input
                  id="enq-site-id"
                  value={siteId}
                  onChange={(e) => setSiteId(e.target.value)}
                  placeholder="UUID of verified institution site"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="enq-trial-id">Trial ID (optional)</Label>
                <Input
                  id="enq-trial-id"
                  value={trialId}
                  onChange={(e) => setTrialId(e.target.value)}
                  placeholder="Optional trial UUID"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="enq-contact">Preferred contact method</Label>
                <Input
                  id="enq-contact"
                  value={contactMethod}
                  onChange={(e) => setContactMethod(e.target.value)}
                  placeholder="EMAIL or PHONE"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="enq-message">Message (optional — avoid unnecessary identifiers)</Label>
              <Textarea
                id="enq-message"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={3}
                placeholder="Questions for the study coordinator..."
              />
            </div>

            <div className="flex items-start gap-2 rounded-md border border-border bg-secondary/40 p-3">
              <Checkbox
                id="enq-consent"
                checked={consentGiven}
                onCheckedChange={(checked) => setConsentGiven(checked === true)}
              />
              <Label htmlFor="enq-consent" className="text-sm font-normal leading-snug">
                I explicitly consent to share this enquiry with the selected verified research
                institution for initial study coordinator contact.
              </Label>
            </div>

            {formError ? (
              <p className="text-sm text-destructive" role="alert">
                {formError}
              </p>
            ) : null}
            {formSuccess ? (
              <p className="text-sm text-primary" role="status">
                {formSuccess}
              </p>
            ) : null}

            <Button type="submit" disabled={submitMutation.isPending}>
              {submitMutation.isPending ? 'Submitting...' : 'Submit enquiry'}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <MessageSquare className="size-4 text-primary" aria-hidden="true" />
              My submitted enquiries
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {enquiriesQuery.isPending ? <Skeleton className="h-32 w-full" /> : null}
            {enquiriesQuery.isError ? (
              <QueryErrorState
                error={enquiriesQuery.error}
                onRetry={() => enquiriesQuery.refetch()}
              />
            ) : null}
            {enquiriesQuery.data && enquiriesQuery.data.items.length === 0 ? (
              <p className="text-sm text-muted-foreground">No enquiries submitted yet.</p>
            ) : null}
            {enquiriesQuery.data?.items.map((item) => (
              <div
                key={item.id}
                className={`space-y-2 rounded-md border p-3 ${
                  selectedId === item.id ? 'border-primary bg-primary-muted/30' : 'border-border'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant="outline">{item.status}</Badge>
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(item.submitted_at)}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">Site: {item.site_id}</p>
                {item.patient_message ? <p className="text-sm">{item.patient_message}</p> : null}
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setSelectedId(item.id)}
                  >
                    View responses
                  </Button>
                  {WITHDRAWABLE.has(item.status) ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={withdrawMutation.isPending}
                      onClick={() => withdrawMutation.mutate(item.id)}
                    >
                      <XCircle className="mr-1 size-3.5" aria-hidden="true" />
                      Withdraw
                    </Button>
                  ) : null}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Coordinator responses</CardTitle>
            <CardDescription>
              {selectedId ? `Enquiry ${selectedId}` : 'Select an enquiry to view responses.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {!selectedId ? (
              <p className="text-sm text-muted-foreground">No enquiry selected.</p>
            ) : messagesQuery.isPending ? (
              <Skeleton className="h-24 w-full" />
            ) : messagesQuery.isError ? (
              <QueryErrorState
                error={messagesQuery.error}
                onRetry={() => messagesQuery.refetch()}
              />
            ) : messagesQuery.data && messagesQuery.data.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No coordinator responses received yet.
              </p>
            ) : (
              messagesQuery.data?.map((msg) => (
                <div key={msg.id} className="rounded-md border border-border p-3 text-sm">
                  <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">{msg.sender_type}</span>
                    <span>{formatDateTime(msg.created_at)}</span>
                  </div>
                  <p>{msg.body}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
