# Multilingual evaluation

The automated query tests cover Hindi, Marathi, mixed scripts, transliteration, negation and fallback. They use constructed examples and have not been reviewed by clinicians. Passing tests does not establish clinical translation quality.

For a release benchmark, collect consented, independently reviewed query and trial relevance judgments in each language. Split by underlying query intent to avoid translation leakage. Measure Precision@K, Recall@K, MRR and NDCG against the same English corpus. Report language detection and terminology precision and recall, including false positives and false negatives. Measure latency and memory for each pinned model revision.

Have bilingual clinical reviewers assess translation fidelity, negation, thresholds, units, inclusion and exclusion. Record disagreements and adjudication. No reviewed translation or retrieval performance estimates are available yet.
