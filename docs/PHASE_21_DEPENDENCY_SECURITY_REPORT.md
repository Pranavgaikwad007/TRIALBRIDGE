# TrialBridge — Phase 21 Dependency Security Report

**Date:** 2026-12-23  
**Measured `npm audit` summary:** `{"info":0,"low":0,"moderate":4,"high":3,"critical":3,"total":10}`

| Package | Severity | Vulnerable Range | Exposure | Fix | Disposition |
|---|---|---|---|---|---|
| `next` | MODERATE | `9.3.4-canary.0 - 16.3.0-preview.10` | Runtime/build | `next@16.5.3` (major) | Deferred: requires App Router / `next-intl` / ESLint CLI migration |
| `postcss` (bundled inside `next`) | HIGH | `<=8.5.22` | Build | `next@16.5.3` (major) | Top-level `postcss@8.5.35` is patched; bundled copy tracks `next` upgrade |
| `vitest`, `@vitest/mocker`, `tinypool`, `vite`, `vite-node`, `esbuild` | CRITICAL / MODERATE | `vitest <=4.1.10` | **Dev/test only** | `vitest@5.1.2` (major) | Not shipped in runtime bundle |
| `jsdom`, `parse5` | HIGH | `jsdom 20.0.0 - 27.0.0` | **Dev/test only** | `jsdom@31.3.0` (major) | Requires Node `>=22.22.2`; update Dockerfile/CI from Node 20 first |

`zod@4.6.7` (`GHSA-mrhx-c7xc-m3w5`) remains **FIXED** from Phase 16.
