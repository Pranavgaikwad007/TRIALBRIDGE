/**
 * Centralised TanStack Query keys.
 *
 * Keeping keys in one place prevents accidental cache fragmentation (e.g. two
 * components inventing subtly different key shapes for the same request) and
 * makes invalidation explicit.
 */

import type { TrialListParams } from './endpoints';
import type { SearchParams } from './endpoints';

export const queryKeys = {
  health: ['health'] as const,
  registries: ['registries', 'status'] as const,
  trials: {
    all: ['trials'] as const,
    list: (params: TrialListParams) => ['trials', 'list', params] as const,
    detail: (registryId: string, registrySource?: string) =>
      ['trials', 'detail', registryId, registrySource ?? null] as const,
    eligibility: (registryId: string, registrySource?: string, useLlm?: boolean) =>
      ['trials', 'eligibility', registryId, registrySource ?? null, Boolean(useLlm)] as const,
  },
  search: {
    semantic: (params: SearchParams) => ['search', 'semantic', params] as const,
    hybrid: (params: SearchParams) => ['search', 'hybrid', params] as const,
  },
  patients: {
    detail: (patientId: string) => ['patients', patientId] as const,
  },
  matches: {
    history: (patientId: string, limit?: number, offset?: number) =>
      ['matches', 'history', patientId, limit ?? null, offset ?? null] as const,
    detail: (evaluationId: string) => ['matches', 'detail', evaluationId] as const,
  },
};
