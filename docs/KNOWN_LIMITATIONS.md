# TrialBridge Known Limitations (Phase 09)

1. **Small synthetic dataset:** `eval/dataset_v1.json` is designed for deterministic software QA (6 trials, 8 queries, 6 extraction cases, 8 matching cases), not statistical benchmarking or clinical validation.
2. **Baseline offline embedder:** The default CI/local fallback (`DeterministicHashEmbedder`) is lexical/feature-hashed, not a medically validated semantic model.
3. **Rule-based extraction boundaries:** Complex nested clinical prose, multi-clause exceptions, and investigator-discretion phrases intentionally fall back to `UNPARSED` / `requires_review=True` rather than risking unsafe mis-parsing.
4. **In-process indexes & rate limiter:** BM25, fallback vector store, and sliding-window rate limiter are process-local; multi-worker production deployments require shared persistent infrastructure.
5. **No clinical eligibility authority:** TrialBridge never determines eligibility, never guarantees site open slots, and requires review by authorized clinical investigators.
6. **External registry coverage:** CTRI and WHO ICTRP integrations remain interface-ready pending authorized structured data access.
7. **Security certification:** Phase 08 establishes strong controls, but production deployment still requires managed secrets, HTTPS enforcement, DB privilege hardening, and independent legal/security assessment.
