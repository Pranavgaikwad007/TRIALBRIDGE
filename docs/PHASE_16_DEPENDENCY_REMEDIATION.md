# TrialBridge — Phase 16 Dependency Remediation Report

**Date:** 2026-12-23  
**Branch:** `phase-16-security-deployment-verification`

## 1. Remediated in Phase 16

- **`zod` (`3.25.76` → `4.6.7`, exact) & `@hookform/resolvers` (`3.10.0` → `5.2.2`, exact)**
  - **Issue closed:** `GHSA-mrhx-c7xc-m3w5` (HIGH — memory exhaustion validating oversized constrained collections).
  - **Migration:** Updated 4 `z.ZodIssueCode.custom` references to `'custom'` in `apps/web/src/components/patient/onboarding-schema.ts`.
  - **Verification:** `tsc --noEmit` PASS, `vitest run` PASS (`13 files / 77 tests`, including all 13 `onboarding-schema.test.ts` cases).
  - **Audit delta:** `11` → `10` vulnerabilities (`4 high` → `3 high`).

## 2. Formally Dispositioned Remaining Advisories (`npm audit` = 10: 4 moderate, 3 high, 3 critical)

Per Phase 16 rules, `npm audit fix --force` was **not** executed blindly for the remaining major breaking upgrades:

| Package | Installed | Severity | Exposure | Required Upgrade | Reason Deferred / Mitigation |
|---|---|---|---|---|---|
| `next` + bundled `postcss` | `next@15.5.31` / `postcss@8.4.31` (top-level `postcss@8.5.35` is patched) | MODERATE / HIGH | Runtime / Build | `next@16.5.3` (major) | Requires full App Router / `next-intl` / `next lint`→ESLint CLI migration and staging smoke verification. |
| `vitest` / `@vitest/mocker` / `tinypool` / `vite` / `vite-node` / `esbuild` | `vitest@2.1.9` / `tinypool@1.1.1` / `vite@5.4.21` / `esbuild@0.21.5` | CRITICAL / MODERATE | **Dev / test only** | `vitest@5.1.2` (major) | Not bundled into production runtime image. Dev servers must never be exposed to untrusted networks. |
| `jsdom` / `parse5` | `jsdom@25.0.1` / `parse5@7.3.0` | HIGH | **Dev / test only** | `jsdom@31.3.0` (major) | `jsdom@31.3.0` requires Node `^22.22.2 || ^24.15.0 || >=26.0.0`, which conflicts with the repository's `node:20.19.1-slim` Dockerfile. Upgrade Dockerfile/CI to Node 22/24 first. |
