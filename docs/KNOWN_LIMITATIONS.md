# TrialBridge Known Limitations (Updated Phase 14)

1. **Small synthetic AI evaluation dataset:** `eval/dataset_v1.json` is designed for deterministic software QA (6 trials, 8 queries, 6 extraction cases, 8 matching cases), not statistical benchmarking or clinical validation.
2. **Baseline offline embedder:** The default CI/local fallback (`DeterministicHashEmbedder`) is lexical/feature-hashed, not a medically validated semantic model. `chromadb` and `sentence-transformers` are optional extras not installed by default.
3. **Rule-based extraction boundaries:** Complex nested clinical prose, multi-clause exceptions, and investigator-discretion phrases intentionally fall back to `UNPARSED` / `requires_review=True` rather than risking unsafe mis-parsing. Measured extraction accuracy is `3/6` (`50.0%`).
4. **In-process indexes & rate limiter:** BM25, fallback vector store, and sliding-window rate limiter are process-local; multi-worker production deployments require shared persistent infrastructure.
5. **No clinical eligibility authority:** TrialBridge never determines eligibility, never guarantees site open slots, and requires review by authorised clinical investigators.
6. **External registry coverage:** CTRI and WHO ICTRP integrations remain compliant non-operational placeholders pending authorised structured data access. No CAPTCHA bypassing or scraping is performed.
7. **Frontend gaps for Phase 13:** Patient enquiry submission/tracking, verified institution coordinator dashboard, site availability editor, and platform admin verification console exist as backend APIs only; web UI pages are not yet built.
8. **No browser E2E suite:** Frontend has unit/component tests (`vitest`), typecheck, lint, and production build, but no automated Playwright/Cypress browser E2E tests yet.
9. **Transactional email not wired:** Password reset, email verification, and staff invitation tokens are generated and stored hashed, but SMTP/email dispatch is not integrated.
10. **Open frontend dependency advisories:** `npm audit --audit-level=high` reports 11 vulnerabilities requiring breaking major upgrades (`next`, `zod`, `vitest`, `jsdom`); see `docs/SECURITY_ASSESSMENT.md`.
11. **No external security/legal certification:** Independent penetration testing, legal/DPDP Act 2023 counsel review, and IEC/IRB approvals are required prior to processing real patient data.
