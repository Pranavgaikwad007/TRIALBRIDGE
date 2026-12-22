'use client';

import { useQuery } from '@tanstack/react-query';
import { Activity, AlertTriangle, BarChart3, CheckCircle2, ShieldAlert } from 'lucide-react';

import { PageHeader } from '@/components/common/page-header';
import { QueryErrorState } from '@/components/common/query-state';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { apiRequest } from '@/lib/api/client';
import { formatDateTime } from '@/lib/utils';

interface RetrievalBlock {
  mrr: number;
  query_count: number;
  [key: string]: number;
}

interface EvaluationReport {
  generated_at: string;
  dataset_version: string;
  dataset_size: {
    trials: number;
    search_queries: number;
    extraction_cases: number;
    matching_cases: number;
  };
  models: {
    embedding_provider: string;
    embedding_model: string;
    embedding_dimension: number;
    rrf_k: number;
    extraction_version: string;
  };
  small_dataset_notice: string;
  retrieval: {
    k: number;
    bm25: RetrievalBlock;
    semantic_baseline: RetrievalBlock;
    hybrid_rrf: RetrievalBlock;
    hybrid_worse_than_single_channel: Array<{
      query_id: string;
      query: string;
      category: string;
      bm25_ndcg: number;
      semantic_ndcg: number;
      hybrid_ndcg: number;
    }>;
  };
  latency_ms: {
    bm25_mean: number;
    semantic_mean: number;
    hybrid_rrf_fuse_mean: number;
  };
  extraction: {
    total: number;
    correct: number;
    category_accuracy: number;
    cases: Array<{
      id: string;
      difficulty: string;
      expected_category: string;
      predicted_category: string;
      correct: boolean;
      requires_review: boolean;
    }>;
  };
  matching: {
    total: number;
    accuracy: number;
    unknown_rate: number;
    false_positive_match_count: number;
    false_positive_match_rate: number;
    per_class: Record<string, { support: number; precision: number; recall: number; f1: number }>;
  };
}

function fmtPct(value: number) {
  return `${(value * 100).toFixed(1)}%`;
}

export default function EvaluationDashboardPage() {
  const query = useQuery({
    queryKey: ['evaluation', 'latest'],
    queryFn: ({ signal }) => apiRequest<EvaluationReport>('/api/v1/evaluation/latest', { signal }),
    retry: false,
  });

  if (query.isPending) {
    return (
      <div className="space-y-4 py-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (query.isError) {
    return (
      <div className="space-y-4 py-6">
        <PageHeader
          eyebrow="Internal QA"
          title="AI Evaluation Dashboard"
          description={<p>Displays actual measured outputs from scripts/run_evaluation.py.</p>}
        />
        <QueryErrorState error={query.error} onRetry={() => query.refetch()} />
      </div>
    );
  }

  const report = query.data;
  const k = report.retrieval.k;
  const pKey = `precision_at_${k}`;
  const rKey = `recall_at_${k}`;
  const nKey = `ndcg_at_${k}`;

  return (
    <div className="space-y-6 py-6">
      <PageHeader
        eyebrow="Internal QA & Reliability"
        title="AI Evaluation Dashboard"
        description={
          <p>
            Dataset v{report.dataset_version} · Generated {formatDateTime(report.generated_at)} ·
            Embedding: <code>{report.models.embedding_model}</code>
          </p>
        }
      />

      <Alert variant="warning">
        <AlertTriangle aria-hidden="true" />
        <AlertTitle>Small synthetic evaluation dataset</AlertTitle>
        <AlertDescription>{report.small_dataset_notice}</AlertDescription>
      </Alert>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Criteria Extraction</CardDescription>
            <CardTitle className="text-2xl">{fmtPct(report.extraction.category_accuracy)}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {report.extraction.correct} / {report.extraction.total} cases correct
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Matching Accuracy</CardDescription>
            <CardTitle className="text-2xl">{fmtPct(report.matching.accuracy)}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {report.matching.total} synthetic criterion cases
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>UNKNOWN Rate</CardDescription>
            <CardTitle className="text-2xl">{fmtPct(report.matching.unknown_rate)}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Conservative safe fallback on missing/invalid data
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>False-Positive MATCH Rate</CardDescription>
            <CardTitle className="text-2xl">
              {fmtPct(report.matching.false_positive_match_rate)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {report.matching.false_positive_match_count} false positive(s)
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <BarChart3 className="size-4 text-primary" aria-hidden="true" />
            Retrieval Comparison (@{k})
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                <th className="py-2 pr-4">Retriever</th>
                <th className="py-2 pr-4">Precision@{k}</th>
                <th className="py-2 pr-4">Recall@{k}</th>
                <th className="py-2 pr-4">MRR</th>
                <th className="py-2 pr-4">NDCG@{k}</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ['BM25 keyword', report.retrieval.bm25],
                  ['Semantic baseline', report.retrieval.semantic_baseline],
                  ['Hybrid (RRF)', report.retrieval.hybrid_rrf],
                ] as const
              ).map(([label, block]) => (
                <tr key={label} className="border-b border-border/60">
                  <td className="py-2.5 pr-4 font-medium">{label}</td>
                  <td className="py-2.5 pr-4">{fmtPct(block[pKey] ?? 0)}</td>
                  <td className="py-2.5 pr-4">{fmtPct(block[rKey] ?? 0)}</td>
                  <td className="py-2.5 pr-4">{(block.mrr ?? 0).toFixed(4)}</td>
                  <td className="py-2.5 pr-4">{(block[nKey] ?? 0).toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {report.retrieval.hybrid_worse_than_single_channel.length > 0 ? (
            <div className="mt-4 space-y-2 rounded-md border border-unknown/30 bg-unknown-soft p-3 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-unknown-foreground">
                <ShieldAlert className="size-4" aria-hidden="true" />
                Queries where Hybrid scored lower than a single channel (disclosed openly)
              </p>
              <ul className="space-y-1">
                {report.retrieval.hybrid_worse_than_single_channel.map((row) => (
                  <li key={row.query_id}>
                    <strong>{row.query_id}</strong> ({row.category}): BM25={row.bm25_ndcg},
                    Semantic={row.semantic_ndcg}, Hybrid={row.hybrid_ndcg}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Activity className="size-4 text-primary" aria-hidden="true" />
              Mean Search Latency (in-process baseline)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p>BM25: {report.latency_ms.bm25_mean.toFixed(4)} ms</p>
            <p>Semantic baseline: {report.latency_ms.semantic_mean.toFixed(4)} ms</p>
            <p>Hybrid RRF fusion: {report.latency_ms.hybrid_rrf_fuse_mean.toFixed(4)} ms</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
              Per-Class Matching Metrics
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {Object.entries(report.matching.per_class).map(([label, stats]) => (
              <div key={label} className="flex flex-wrap items-center justify-between gap-2">
                <Badge variant="outline">{label}</Badge>
                <span className="text-xs text-muted-foreground">
                  n={stats.support} · P={stats.precision.toFixed(2)} · R={stats.recall.toFixed(2)} ·
                  F1={stats.f1.toFixed(2)}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
