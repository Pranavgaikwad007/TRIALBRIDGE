/**
 * Central API configuration for the TrialBridge frontend.
 *
 * Backend URL resolution order:
 *  1. `NEXT_PUBLIC_API_BASE_URL` (explicit, e.g. https://api.example.org)
 *  2. `/api/proxy` — a same-origin path rewritten by `next.config.mjs` to the
 *     backend origin. This avoids CORS entirely during local development.
 */

const _rawApiBaseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? '').trim();
export const API_BASE_URL = (_rawApiBaseUrl || '/api/proxy').replace(/\/+$/, '');

/**
 * The patient-data API key is held in `sessionStorage` (cleared when the tab
 * closes) rather than `localStorage`, to reduce how long it lingers on a shared
 * device. Session reads/writes are centralised in `@/lib/session`.
 *
 * SECURITY LIMITATION: this is a *development scaffold*. The backend has no
 * per-user identity/authorisation yet, so this key is not a substitute for real
 * authentication. Never use real patient data with this build.
 */
export const PATIENT_KEY_STORAGE = 'trialbridge.patient_api_key';

/** Storage key for locally saved trials (see the saved-trials hook). */
export const SAVED_TRIALS_STORAGE = 'trialbridge.saved_trials';

/** Storage key for recent searches. */
export const RECENT_SEARCHES_STORAGE = 'trialbridge.recent_searches';

/** Storage key for recently viewed trials. */
export const RECENTLY_VIEWED_STORAGE = 'trialbridge.recently_viewed';

/** Safety copy reused across the app. Mirrors the backend notices. */
export const CLINICAL_SAFETY_DISCLAIMER =
  'These results are informational and do not determine clinical trial eligibility. Final eligibility is determined by authorised clinical investigators.';

export const HOSPITAL_AVAILABILITY_NOTICE =
  'Hospital-level participant availability is UNVERIFIED unless confirmed through an authorised source. A registry recruitment status does not confirm that any hospital site has an open slot.';

export const HOSPITAL_AVAILABILITY_NOTICE_SUMMARY =
  'Recruitment status is based on public clinical trial registry data. It does not guarantee that a hospital or research centre currently has open slots. Please confirm availability directly with the study site.';

export const SYNTHETIC_DATA_NOTICE =
  'This build is for development and demonstration only. Use synthetic profiles — never submit real patient information.';
