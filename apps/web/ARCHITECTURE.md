# TrialBridge Web Architecture (Planned)

## Stack
- Next.js (App Router)
- TypeScript
- Tailwind CSS

## Planned Folder Layout

```text
apps/web/
├── src/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx                  # Patient-friendly landing & search entry
│   │   ├── trials/
│   │   │   ├── page.tsx              # Search results with filters & status badges
│   │   │   └── [registryId]/page.tsx # Eligibility breakdown, sites, official link
│   │   └── registries/page.tsx       # Data source transparency & freshness status
│   ├── components/
│   │   ├── TrialCard.tsx
│   │   ├── StatusBadge.tsx           # Distinguishes RECRUITING vs ACTIVE_NOT_RECRUITING
│   │   ├── AvailabilityBadge.tsx     # Displays UNVERIFIED hospital availability clearly
│   │   └── LocationList.tsx
│   ├── lib/
│   │   └── api-client.ts             # Typed client for FastAPI /api/v1 endpoints
│   └── types/
│       └── trial.ts
└── package.json
```

## Key UX & Safety Principles
1. Never present `ACTIVE_NOT_RECRUITING` as open for enrollment.
2. Always label hospital-level participant availability as `UNVERIFIED` unless confirmed through an authorised source.
3. Link prominently to the official registry page (`registry_url`) and preserve source attribution.
4. Keep patient inputs local/minimal until formal privacy and consent workflows are implemented.
