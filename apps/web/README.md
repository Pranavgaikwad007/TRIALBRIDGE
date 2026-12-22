# TrialBridge Web

The patient-facing Next.js application for **clinical trial discovery** and
**explainable patient-to-trial matching**. It is a thin, typed client over the
FastAPI backend in `apps/api` — it never fabricates registry data, coordinates or
eligibility outcomes, and it presents every result with its source and freshness.

> **Safety first.** TrialBridge is an information-support tool. It does not
> diagnose, does not determine eligibility, and never presents a registry
> recruitment status as proof that a specific hospital has an open place. Final
> eligibility is always decided by authorised clinical investigators. This build
> is for development and demonstration — **use synthetic profiles only**.

## Stack

- **Next.js 15** (App Router) · **React 19** · **TypeScript** (strict)
- **Tailwind CSS** with CSS-variable design tokens
- **TanStack Query v5** for server state, **React Hook Form + Zod** for forms
- **Radix UI** primitives (shadcn-style components) · **Lucide** icons
- **Vitest** + **Testing Library** for tests

## Getting started

```bash
cd apps/web
npm install
cp .env.example .env.local   # optional; sensible defaults apply
npm run dev                  # http://localhost:3000
```

The backend must be reachable. By default the app proxies `/api/proxy/*` to
`TRIALBRIDGE_API_ORIGIN` (default `http://localhost:8000`), so no CORS setup is
required for local development.

### Scripts

| Script | Purpose |
| --- | --- |
| `npm run dev` | Start the development server |
| `npm run build` | Production build |
| `npm run start` | Serve the production build |
| `npm run lint` | ESLint (`next lint`) |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run test` | Vitest (single run) |
| `npm run test:watch` | Vitest (watch mode) |

## Routes

**Public**

| Route | Description |
| --- | --- |
| `/` | Landing page |
| `/trials` | Trial discovery: keyword + hybrid (semantic) search, filters, pagination |
| `/trials/[registryId]` | Full trial record: criteria in original registry wording, locations, contacts, freshness |
| `/about`, `/how-it-works`, `/privacy` | Informational pages |

**Patient workspace** (`/app/*`, requires a patient-data key)

| Route | Description |
| --- | --- |
| `/app/dashboard` | Overview: profile completeness, recent comparisons, saved trials |
| `/app/profile` | Full recorded profile with sources and dates |
| `/app/profile/onboarding` | Multi-step profile builder |
| `/app/medical` | Comparable medical information only |
| `/app/matches` | Run a profile-vs-criteria comparison |
| `/app/matches/[evaluationId]` | Stored criterion-level comparison |
| `/app/saved` | Browser-local saved trials |
| `/app/settings` | Connect/change the patient-data key |

## Patient access

The backend protects patient-data routes with an `X-Patient-API-Key` scope. The
key and the selected profile id are entered in **Settings** and held in
`sessionStorage` (cleared when the tab closes).

> **SECURITY LIMITATION.** The backend has no per-user identity yet, so this is a
> *development scaffold*, not real authentication. Do not use real patient data.

Patient data is never persisted in the browser: only the key, the profile id, and
user-chosen shortcuts (saved trials, recent searches) are stored. Medical facts
live on the backend behind the patient-data scope.

## Testing

```bash
npm run test
```

Tests run fully offline with mocked HTTP transport and synthetic fixtures — no
live registry calls, no real models, no network. See
[ARCHITECTURE.md](./ARCHITECTURE.md) for the full design and safety rules.
