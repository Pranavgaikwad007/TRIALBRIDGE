'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';

import { getMe, logoutAccount } from '@/lib/api/auth-endpoints';
import { ApiError } from '@/lib/api/client';

export const AUTH_QUERY_KEY = ['auth', 'me'] as const;

/**
 * Current authenticated user session backed by HttpOnly server cookies.
 * Never persists long-lived tokens in `localStorage`.
 */
export function useAuth() {
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: AUTH_QUERY_KEY,
    queryFn: ({ signal }) => getMe(signal),
    retry: (failureCount, error) => {
      if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
        return false;
      }
      return failureCount < 1;
    },
    staleTime: 60_000,
  });

  async function signOut() {
    try {
      await logoutAccount();
    } finally {
      queryClient.setQueryData(AUTH_QUERY_KEY, null);
      queryClient.invalidateQueries({ queryKey: AUTH_QUERY_KEY });
    }
  }

  return {
    user: query.data ?? null,
    isAuthenticated: Boolean(query.data),
    isLoading: query.isPending,
    refetch: query.refetch,
    signOut,
  };
}
