'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';

import {
  getNearbySites,
  getSite,
  getSiteTrials,
  getSiteVerificationStates,
  getTrialSites,
  listSites,
  type NearbySitesParams,
  type SiteListParams,
} from '@/lib/api/endpoints';
import { queryKeys } from '@/lib/api/query-keys';

/**
 * Research-centre queries.
 *
 * These are read-only, public-scope queries (no patient key required). The
 * nearby query stays disabled until explicit coordinates are supplied — the
 * client never substitutes an IP-derived or otherwise implicit location.
 */

export function useSites(params: SiteListParams) {
  return useQuery({
    queryKey: queryKeys.sites.list(params),
    queryFn: ({ signal }) => listSites(params, signal),
    placeholderData: keepPreviousData,
  });
}

export function useNearbySites(params: NearbySitesParams | null) {
  return useQuery({
    queryKey: queryKeys.sites.nearby(params ?? { latitude: 0, longitude: 0 }),
    queryFn: ({ signal }) => getNearbySites(params as NearbySitesParams, signal),
    enabled: params !== null,
    placeholderData: keepPreviousData,
  });
}

export function useSite(siteId: string) {
  return useQuery({
    queryKey: queryKeys.sites.detail(siteId),
    queryFn: ({ signal }) => getSite(siteId, signal),
    enabled: Boolean(siteId),
    retry: false,
  });
}

export function useSiteTrials(siteId: string) {
  return useQuery({
    queryKey: queryKeys.sites.trials(siteId),
    queryFn: ({ signal }) => getSiteTrials(siteId, signal),
    enabled: Boolean(siteId),
    retry: false,
  });
}

export function useTrialSites(registryId: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.trials.sites(registryId),
    queryFn: ({ signal }) => getTrialSites(registryId, signal),
    enabled: Boolean(registryId) && enabled,
    retry: false,
  });
}

export function useSiteVerificationStates() {
  return useQuery({
    queryKey: queryKeys.sites.verificationStates,
    queryFn: ({ signal }) => getSiteVerificationStates(signal),
    staleTime: 60 * 60 * 1000,
  });
}
