# TrialBridge Web Architecture

## Stack

- **Next.js 15** (App Router, React Server Components by default)
- **React 19** · **TypeScript** (strict)
- **Tailwind CSS** with CSS-variable design tokens (`src/app/globals.css`,
  mapped in `tailwind.config.ts`)
- **TanStack Query v5** (server state) · **React Hook Form + Zod** (forms)
- **Radix UI** primitives wrapped as `src/components/ui/*` · **Lucide** icons
- **Vitest** + **@testing-library/react** (jsdom)

## Folder layout

```text
apps/web/
├── src/
│   ├── app/
│   │   ├── (public)/              # Unauthenticated route group
│   │   │   ├── page.tsx           # Landing
│   │   │   ├── trials/            # Discovery list + [registryId] detail
│   │   │   ├── about/ how-it-works/ privacy/
│   │   │   └── layout.tsx
│   │   ├── app/                   # Patient workspace (key-gated)
│   │   │   ├── dashboard/ profile/ medical/ matches/ saved/ settings/
│   │   │   └── layout.tsx         # SiteHeader + sidebar/mobile nav
│   │   ├── globals.css  layout.tsx  providers.tsx
│   ├── components/
│   │   ├── app/                   # PatientAccessGate, SettingsView
│   │   ├── common/                # PageHeader/Section, query states, notices
│   │   ├── matching/              # OutcomeBadge, CriterionResult, match views
│   │   ├── patient/               # Onboarding, profile, dashboard, saved views
│   │   ├── trials/                # Discovery, trial card/detail, status badges
│   │   ├── layout/ brand/ ui/
│   ├── lib/
│   │   ├── api/                   # client (fetch), endpoints, query-keys, config
│   │   ├── hooks/                 # use-patient, use-session, local-list hooks
│   │   ├── session.ts store.ts    # sessionStorage-backed stores
│   │   ├── patient.ts trials.ts trial-mappers.ts utils.ts
│   └── types/api.ts               # Typed mirrors of FastAPI response schemas
└── package.json  vitest.config.ts  vitest.setup.ts
```

## Data flow

1. **API base resolution.** `NEXT_PUBLIC_API_BASE_URL` if set, otherwise
   `/api/proxy`, which `next.config.mjs` rewrites to `TRIALBRIDGE_API_ORIGIN`
   (default `http://localhost:8000`). Using a same-origin proxy avoids CORS
   entirely in development.
2. **Typed client.** `lib/api/client.ts` (`apiRequest`) builds URLs, attaches the
   patient-data key **only** to patient-scoped requests, normalises all failures
   into a single `ApiError` (status, safe `detail`, network/timeout flags), and
   supports `AbortSignal` cancellation.
3. **Endpoint helpers.** `lib/api/endpoints.ts` maps 1:1 to backend routes — no
   response is ever fabricated on the client.
4. **Query keys.** `lib/api/query-keys.ts` centralises TanStack Query keys to
   avoid cache fragmentation.
5. **Server state.** Components use TanStack Query via `lib/hooks/*`. Queries use
   `retry: 1`, `staleTime: 30_000`, `refetchOnWindowFocus: false`; patient-data
   queries use `retry: false` so auth failures surface immediately.

## Patient session & route protection

The backend protects patient-data routes with an `X-Patient-API-Key` scope.
The frontend models this as a **session** = `(apiKey, patientId)` held in
`sessionStorage` (`lib/session.ts`), exposed reactively through
`usePatientSession()` (`useSyncExternalStore`, so the server render and hydration
agree on an empty session).

Every `/app/*` page except Settings is wrapped in `PatientAccessGate`
(`components/app/patient-access-gate.tsx`). The gate renders a neutral skeleton
until the first client effect, then either:

- a **"Patient access required"** card (no key) → link to `/app/settings`, or
- a **"No profile selected"** card (key present, no profile) → link to onboarding.

Onboarding uses `requireProfile={false}` because building a profile is how you
obtain one.

> **SECURITY LIMITATION.** The backend has no per-user identity/authorisation yet.
> This key is a **development scaffold**, not real authentication, and fails closed
> on the server. Never use real patient information with this build.

## Safety rules enforced in the UI

These mirror the backend's own wording so the two never contradict each other:

1. **Three-state outcomes only.** `MATCH` / `DOES_NOT_MATCH` / `UNKNOWN`.
   `UNKNOWN` is never styled as success and is described as a request for more
   information (`components/matching/outcome-badge.tsx`). No percentage or
   probability of eligibility is ever computed or shown.
2. **Registry status ≠ site availability.** `RegistryStatusBadge` and
   `AvailabilityBadge` are separate; `ACTIVE_NOT_RECRUITING` is never rendered as
   recruiting; hospital availability defaults to `UNVERIFIED`.
3. **Missing information is preserved.** Onboarding uses a tri-state answer per
   section (`unanswered` / `none` / `listed`); only `listed` sections emit facts,
   so a skipped question can never become a negative medical finding. "Prefer not
   to say" for sex maps to `null` (evaluated as `UNKNOWN`), never a guess.
4. **Original registry wording is always shown** alongside any interpretation
   (`CriterionResultCard`), with the evidence (and its source) that informed it.
5. **Synthetic-data notice** on patient surfaces; no direct identifiers are
   collected; profiles are identified by id, not name.

## Key UX & safety principles (carried from Phase 01)

1. Never present `ACTIVE_NOT_RECRUITING` as open for enrolment.
2. Always label hospital-level participant availability as `UNVERIFIED` unless
   confirmed through an authorised source.
3. Link prominently to the official registry page (`registry_url`) and preserve
   source attribution.
4. Keep patient inputs local/minimal; hold sensitive values in `sessionStorage`
   only, never in the URL or logs.

## Privacy posture

- Medical facts are **never** persisted in the browser — they live on the backend
  behind the patient-data scope. `lib/store.ts` only stores the session key, the
  profile id, and user-chosen shortcuts (saved trials, recent searches, recently
  viewed).
- `ApiError` carries only the backend's generic `detail`; patient values are never
  attached to errors or logged.
- No mapping provider, analytics or third-party script is loaded by this build, so
  no location or identifier leaves the browser.

## Testing

`npm run test` runs Vitest in jsdom with a shared setup
(`vitest.setup.ts`) that stubs `matchMedia`, `ResizeObserver` and `scrollTo`.

Coverage includes: API client behaviour (auth-header scoping, error mapping,
network failure, 204), the patient session store (persistence location, snapshot
stability, subscriptions), the patient-access gate (no patient content without a
key/profile), onboarding validation and payload mapping (tri-state semantics,
"prefer not to say", numeric validation), profile completeness and fact
grouping, and the three-state outcome badge. All tests use **mocked HTTP
transport and synthetic fixtures** — no live registry calls, no real models, no
network.
