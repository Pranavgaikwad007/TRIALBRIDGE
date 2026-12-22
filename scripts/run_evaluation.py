#!/usr/bin/env python3
"""Reproducible AI evaluation runner for TrialBridge (Phase 09).

Runs actual BM25, semantic, and hybrid retrieval, real rule-based criteria
extraction, and real deterministic criterion-level evaluation against
``eval/dataset_v1.json``. Writes strictly measured metrics (no fabricated
scores) to ``eval/latest_report.json``.

Usage:
    python scripts/run_evaluation.py
    python scripts/run_evaluation.py --k 3 --output eval/latest_report.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.integrations.bm25 import BM25Document, InMemoryBM25Index  # noqa: E402
from app.integrations.vector_store import InMemoryVectorStore, VectorRecord  # noqa: E402
from app.services.criteria_extraction import (  # noqa: E402
    EXTRACTION_VERSION,
    EligibilityCriteriaExtractor,
    ExtractedCriterion,
)
from app.services.eligibility_evaluator import (  # noqa: E402
    PatientContext,
    PatientFactView,
    evaluate_criterion,
)
from app.services.embedding_service import DeterministicEmbeddingModel  # noqa: E402
from app.services.evaluation_metrics import (  # noqa: E402
    aggregate_retrieval_metrics,
    classification_metrics,
    ndcg_at_k,
)


def _trial_text(trial: dict[str, Any]) -> str:
    return " ".join(
        [
            trial["title"],
            trial["brief_summary"],
            " ".join(trial.get("conditions", [])),
            " ".join(trial.get("interventions", [])),
            trial.get("study_phase", ""),
            " ".join(trial.get("countries", [])),
            " ".join(trial.get("cities", [])),
            trial.get("eligibility_text", ""),
        ]
    )


def _rrf_fuse(
    bm25_ids: list[str],
    sem_ids: list[str],
    *,
    rrf_k: int = 60,
    bm25_weight: float = 1.0,
    sem_weight: float = 1.0,
) -> list[str]:
    scores: dict[str, float] = {}
    for rank, doc_id in enumerate(bm25_ids, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + bm25_weight / (rrf_k + rank)
    for rank, doc_id in enumerate(sem_ids, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + sem_weight / (rrf_k + rank)
    return [doc_id for doc_id, _ in sorted(scores.items(), key=lambda pair: pair[1], reverse=True)]


def run_evaluation(dataset_path: Path, *, k: int = 3) -> dict[str, Any]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    trials = dataset["trials"]
    queries = dataset["search_queries"]
    extraction_cases = dataset["extraction_cases"]
    matching_cases = dataset["matching_cases"]

    # 1. Build real derived indexes (BM25 + deterministic baseline embeddings).
    bm25 = InMemoryBM25Index(k1=1.5, b=0.75)
    embedder = DeterministicEmbeddingModel(dimension=256)
    vector_store = InMemoryVectorStore()

    bm25_docs: list[BM25Document] = []
    vec_records: list[VectorRecord] = []
    texts = [_trial_text(t) for t in trials]
    embeddings = embedder.encode(texts)

    for trial, text, vec in zip(trials, texts, embeddings):
        rid = trial["registry_id"]
        bm25_docs.append(
            BM25Document(
                id=f"{rid}::FULL",
                trial_id=rid,
                text=text,
                metadata={"trial_id": rid, "study_phase": trial.get("study_phase", "")},
            )
        )
        vec_records.append(
            VectorRecord(
                id=f"{rid}::FULL",
                embedding=vec,
                text=text,
                metadata={"trial_id": rid, "study_phase": trial.get("study_phase", "")},
            )
        )

    bm25.index(bm25_docs)
    vector_store.upsert(vec_records)

    # 2. Evaluate BM25, semantic, and hybrid retrieval.
    bm25_pairs: list[tuple[list[str], dict[str, int]]] = []
    sem_pairs: list[tuple[list[str], dict[str, int]]] = []
    hyb_pairs: list[tuple[list[str], dict[str, int]]] = []
    bm25_ms: list[float] = []
    sem_ms: list[float] = []
    hyb_ms: list[float] = []
    hybrid_regressions: list[dict[str, Any]] = []

    for q in queries:
        grades = q["relevance_grades"]
        qtext = q["query"]

        t0 = time.perf_counter()
        b_hits = bm25.query(qtext, limit=len(trials))
        bm25_ms.append((time.perf_counter() - t0) * 1000.0)
        b_ids = [h.trial_id for h in b_hits]

        t0 = time.perf_counter()
        q_vec = embedder.encode([qtext])[0]
        s_hits = vector_store.query(q_vec, limit=len(trials))
        sem_ms.append((time.perf_counter() - t0) * 1000.0)
        s_ids = [str(h.metadata["trial_id"]) for h in s_hits]

        t0 = time.perf_counter()
        h_ids = _rrf_fuse(b_ids, s_ids, rrf_k=60)
        hyb_ms.append((time.perf_counter() - t0) * 1000.0)

        bm25_pairs.append((b_ids, grades))
        sem_pairs.append((s_ids, grades))
        hyb_pairs.append((h_ids, grades))

        b_ndcg = ndcg_at_k(b_ids, grades, k)
        s_ndcg = ndcg_at_k(s_ids, grades, k)
        h_ndcg = ndcg_at_k(h_ids, grades, k)
        if h_ndcg + 1e-9 < max(b_ndcg, s_ndcg):
            hybrid_regressions.append(
                {
                    "query_id": q["id"],
                    "query": qtext,
                    "category": q["category"],
                    "bm25_ndcg": round(b_ndcg, 4),
                    "semantic_ndcg": round(s_ndcg, 4),
                    "hybrid_ndcg": round(h_ndcg, 4),
                }
            )

    # 3. Evaluate rule-based criteria extraction.
    extractor = EligibilityCriteriaExtractor()
    extraction_results: list[dict[str, Any]] = []
    ext_correct = 0
    for case in extraction_cases:
        header = (
            "Inclusion Criteria:\n"
            if case["classification"] == "INCLUSION"
            else "Exclusion Criteria:\n"
        )
        fake_trial = SimpleNamespace(
            eligibility_criteria_raw=f"{header}- {case['text']}",
            minimum_age=None,
            maximum_age=None,
            sex=None,
            healthy_volunteers=None,
            inclusion_criteria=[],
            exclusion_criteria=[],
        )
        extracted = extractor.extract(fake_trial)
        top = extracted[0] if extracted else None
        pred_cat = top.category if top else "NONE"
        matched = pred_cat == case["expected_category"]
        if matched:
            ext_correct += 1
        extraction_results.append(
            {
                "id": case["id"],
                "difficulty": case["difficulty"],
                "expected_category": case["expected_category"],
                "predicted_category": pred_cat,
                "correct": matched,
                "requires_review": bool(top.requires_review) if top else True,
            }
        )

    # 4. Evaluate deterministic criterion-level matching.
    now = datetime.now(timezone.utc)
    match_pairs: list[tuple[str, str]] = []
    match_details: list[dict[str, Any]] = []
    for case in matching_cases:
        p = case["patient"]
        facts = [
            PatientFactView(
                id=f"f-{idx}",
                fact_type=f["fact_type"],
                code=f.get("code"),
                display=f.get("display"),
                status=f.get("status", "ACTIVE"),
                value_numeric=f.get("value_numeric"),
                value_text=f.get("value_text"),
                unit=f.get("unit"),
                unit_normalized=f.get("unit"),
                onset_date=None,
                duration_days=None,
                measured_at=(now - timedelta(days=f["days_ago"])) if "days_ago" in f else now,
                source="SYNTHETIC",
                confidence=f.get("confidence", "CERTAIN"),
                recorded_at=now,
            )
            for idx, f in enumerate(p.get("facts", []))
        ]
        ctx = PatientContext(
            profile_id=case["id"],
            age_years=p.get("age_years"),
            date_of_birth=None,
            sex=p.get("sex"),
            country=None,
            city=None,
            region=None,
            source="SYNTHETIC",
            facts=facts,
        )
        c = case["criterion"]
        crit = ExtractedCriterion(
            criterion_id=c["criterion_id"],
            classification=c["classification"],
            category=c["category"],
            original_text=c["original_text"],
            normalized_description=None,
            operator=c["operator"],
            value_min=c.get("value_min"),
            value_max=c.get("value_max"),
            value_text=c.get("value_text"),
            unit=c.get("unit"),
            unit_normalized=c.get("unit"),
            entities={"terms": list(c.get("entities", []))} if c.get("entities") else {},
            temporal_condition=c.get("temporal_condition"),
            confidence=1.0,
            extraction_method="MANUAL",
            requires_review=False,
        )
        res = evaluate_criterion(crit, ctx, now=now)
        pred = res.outcome.value if hasattr(res.outcome, "value") else str(res.outcome)
        gold = case["expected_outcome"]
        match_pairs.append((gold, pred))
        match_details.append(
            {
                "id": case["id"],
                "scenario": case["scenario"],
                "expected": gold,
                "predicted": pred,
                "correct": gold == pred,
                "original_text_preserved": bool(crit.original_text == c["original_text"]),
            }
        )

    return {
        "generated_at": now.isoformat(),
        "dataset_version": dataset["dataset_version"],
        "dataset_size": {
            "trials": len(trials),
            "search_queries": len(queries),
            "extraction_cases": len(extraction_cases),
            "matching_cases": len(matching_cases),
        },
        "models": {
            "embedding_provider": embedder.info.provider,
            "embedding_model": embedder.info.model_name,
            "embedding_dimension": embedder.info.dimension,
            "bm25": {"k1": 1.5, "b": 0.75},
            "rrf_k": 60,
            "extraction_version": EXTRACTION_VERSION,
        },
        "small_dataset_notice": (
            "Measured on a small synthetic QA dataset (6 trials, 8 queries, 6 extraction cases, "
            "8 matching cases). These numbers verify software behavior and are NOT evidence of "
            "clinical validity or production retrieval accuracy."
        ),
        "retrieval": {
            "k": k,
            "bm25": aggregate_retrieval_metrics(bm25_pairs, k=k),
            "semantic_baseline": aggregate_retrieval_metrics(sem_pairs, k=k),
            "hybrid_rrf": aggregate_retrieval_metrics(hyb_pairs, k=k),
            "hybrid_worse_than_single_channel": hybrid_regressions,
        },
        "latency_ms": {
            "bm25_mean": round(sum(bm25_ms) / len(bm25_ms), 4) if bm25_ms else 0.0,
            "semantic_mean": round(sum(sem_ms) / len(sem_ms), 4) if sem_ms else 0.0,
            "hybrid_rrf_fuse_mean": round(sum(hyb_ms) / len(hyb_ms), 4) if hyb_ms else 0.0,
        },
        "extraction": {
            "total": len(extraction_cases),
            "correct": ext_correct,
            "category_accuracy": round(ext_correct / len(extraction_cases), 4)
            if extraction_cases
            else 0.0,
            "cases": extraction_results,
        },
        "matching": {
            **classification_metrics(match_pairs, ["MATCH", "DOES_NOT_MATCH", "UNKNOWN"]),
            "cases": match_details,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run TrialBridge Phase 09 AI evaluation.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "eval" / "dataset_v1.json",
        help="Path to evaluation dataset JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "eval" / "latest_report.json",
        help="Path to write measured JSON report.",
    )
    parser.add_argument("--k", type=int, default=3, help="Cutoff K for retrieval metrics.")
    args = parser.parse_args()

    report = run_evaluation(args.dataset, k=args.k)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote measured evaluation report to {args.output}")
    print(json.dumps(report["retrieval"], indent=2))
    print(f"Extraction category accuracy: {report['extraction']['category_accuracy']}")
    print(f"Matching accuracy: {report['matching']['accuracy']}")
    print(f"Matching UNKNOWN rate: {report['matching']['unknown_rate']}")
    print(f"False-positive MATCH rate: {report['matching']['false_positive_match_rate']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
