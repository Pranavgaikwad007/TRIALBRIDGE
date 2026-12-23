/**
 * Phase 13: Typed API helpers for institutions, sites, enquiries, and admin ops.
 * Every call maps 1:1 to an existing FastAPI endpoint; authorization is always
 * enforced server-side by JWT + RBAC + institution verification checks.
 */

import type { PaginatedResponse, RegistryStatusResponse } from '@/types/api';
import { apiRequest } from './client';
import { toQueryString } from '@/lib/utils';

export interface InstitutionRecord {
  id: string;
  owner_user_id: string;
  name: string;
  institution_type: string;
  city: string;
  state: string | null;
  country: string;
  postal_code: string | null;
  address_line1: string | null;
  website: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  registration_number: string | null;
  accreditation_body: string | null;
  verification_status: 'PENDING_VERIFICATION' | 'VERIFIED' | 'REJECTED' | 'SUSPENDED' | string;
  verified_at: string | null;
  verification_note: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface InstitutionSiteRecord {
  id: string;
  institution_id: string;
  site_name: string;
  city: string;
  state: string | null;
  country: string;
  availability_status: string;
  availability_last_confirmed_at: string | null;
  availability_stale: boolean;
  created_at: string;
}

export interface PatientEnquiryRecord {
  id: string;
  patient_profile_id: string;
  patient_user_id: string;
  institution_id: string;
  site_id: string;
  trial_id: string | null;
  status: string;
  preferred_contact_method: string;
  patient_message: string | null;
  consent_given: boolean;
  consent_scope: string;
  consent_purpose: string;
  submitted_at: string;
  received_at: string | null;
  closed_at: string | null;
  withdrawn_at: string | null;
}

export interface EnquiryMessageRecord {
  id: string;
  enquiry_id: string;
  sender_user_id: string;
  sender_type: string;
  body: string;
  visible_to_patient: boolean;
  created_at: string;
}

export interface EnquiryStatusHistoryRecord {
  id: string;
  enquiry_id: string;
  previous_status: string | null;
  new_status: string;
  changed_by_user_id: string;
  note: string | null;
  created_at: string;
}

export interface AuditEventRecord {
  id: string;
  actor_id: string | null;
  actor_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  outcome: string;
  created_at: string;
}

/* ---------------- Patient enquiries ---------------- */

export function listMyEnquiries(status?: string, page = 1, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<PatientEnquiryRecord>>(
    `/api/v1/patients/me/enquiries${toQueryString({ status, page, page_size: 20 })}`,
    { signal },
  );
}

export function submitPatientEnquiry(payload: {
  patient_profile_id: string;
  site_id: string;
  trial_id?: string | null;
  preferred_contact_method: string;
  patient_message?: string | null;
  consent_given: boolean;
  consent_scope: string;
  consent_purpose: string;
}) {
  return apiRequest<PatientEnquiryRecord>('/api/v1/enquiries', {
    method: 'POST',
    json: payload,
  });
}

export function withdrawPatientEnquiry(enquiryId: string, reason?: string) {
  return apiRequest<PatientEnquiryRecord>(
    `/api/v1/enquiries/${encodeURIComponent(enquiryId)}/withdraw`,
    { method: 'POST', json: { reason: reason || null } },
  );
}

export function getEnquiryMessages(enquiryId: string, signal?: AbortSignal) {
  return apiRequest<EnquiryMessageRecord[]>(
    `/api/v1/enquiries/${encodeURIComponent(enquiryId)}/messages`,
    { signal },
  );
}

export function getEnquiryHistory(enquiryId: string, signal?: AbortSignal) {
  return apiRequest<EnquiryStatusHistoryRecord[]>(
    `/api/v1/enquiries/${encodeURIComponent(enquiryId)}/history`,
    { signal },
  );
}

/* ---------------- Institution / staff workflows ---------------- */

export function registerInstitution(payload: {
  name: string;
  institution_type: string;
  city: string;
  country: string;
  state?: string;
  contact_email?: string;
  registration_number?: string;
  accreditation_body?: string;
}) {
  return apiRequest<InstitutionRecord>('/api/v1/institutions', {
    method: 'POST',
    json: payload,
  });
}

export function getMyInstitution(signal?: AbortSignal) {
  return apiRequest<InstitutionRecord>('/api/v1/institutions/me', { signal });
}

export function listInstitutionSites(signal?: AbortSignal) {
  return apiRequest<InstitutionSiteRecord[]>('/api/v1/institutions/me/sites', { signal });
}

export function createInstitutionSite(payload: {
  site_name: string;
  city: string;
  country: string;
  state?: string;
}) {
  return apiRequest<InstitutionSiteRecord>('/api/v1/institutions/me/sites', {
    method: 'POST',
    json: payload,
  });
}

export function updateSiteAvailability(
  siteId: string,
  payload: {
    availability_status: string;
    verification_source?: string;
    explanation?: string;
  },
) {
  return apiRequest<InstitutionSiteRecord>(
    `/api/v1/sites/${encodeURIComponent(siteId)}/availability`,
    { method: 'POST', json: payload },
  );
}

export function listInstitutionEnquiries(status?: string, page = 1, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<PatientEnquiryRecord>>(
    `/api/v1/institutions/me/enquiries${toQueryString({ status, page, page_size: 50 })}`,
    { signal },
  );
}

export function updateInstitutionEnquiryStatus(
  enquiryId: string,
  payload: { new_status: string; note?: string },
) {
  return apiRequest<PatientEnquiryRecord>(
    `/api/v1/institutions/me/enquiries/${encodeURIComponent(enquiryId)}/status`,
    { method: 'PATCH', json: payload },
  );
}

export function respondToInstitutionEnquiry(
  enquiryId: string,
  payload: { message: string; visible_to_patient: boolean },
) {
  return apiRequest<EnquiryMessageRecord>(
    `/api/v1/institutions/me/enquiries/${encodeURIComponent(enquiryId)}/respond`,
    { method: 'POST', json: payload },
  );
}

/* ---------------- Admin workflows ---------------- */

export function adminListInstitutions(verificationStatus?: string, signal?: AbortSignal) {
  return apiRequest<PaginatedResponse<InstitutionRecord>>(
    `/api/v1/admin/institutions${toQueryString({
      verification_status: verificationStatus || undefined,
      page: 1,
      page_size: 100,
    })}`,
    { signal },
  );
}

export function adminInstitutionAction(
  institutionId: string,
  action: 'verify' | 'reject' | 'suspend',
  note?: string,
) {
  return apiRequest<InstitutionRecord>(
    `/api/v1/admin/institutions/${encodeURIComponent(institutionId)}/${action}`,
    { method: 'POST', json: { note: note || null } },
  );
}

export function adminListAuditEvents(limit = 50, signal?: AbortSignal) {
  return apiRequest<AuditEventRecord[]>(
    `/api/v1/auth/admin/audit-events${toQueryString({ limit })}`,
    { signal },
  );
}

export function getAdminRegistryStatuses(signal?: AbortSignal) {
  return apiRequest<RegistryStatusResponse[]>('/api/v1/registries/status', { signal });
}
