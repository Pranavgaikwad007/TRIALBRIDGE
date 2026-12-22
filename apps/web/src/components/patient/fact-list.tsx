import { Badge } from '@/components/ui/badge';
import { factTypeLabel, factValueLabel, groupFactsByType, sourceLabel } from '@/lib/patient';
import { formatDate } from '@/lib/utils';
import type { PatientFact } from '@/types/api';

/**
 * Read-only rendering of recorded facts.
 *
 * Every fact is shown with its own source and recording date. Nothing is
 * inferred: a fact that was never recorded simply does not appear, and an empty
 * section is described as "nothing recorded" rather than "none".
 */
export function FactList({ facts }: { facts: PatientFact[] }) {
  const groups = groupFactsByType(facts);

  if (groups.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Nothing has been recorded here yet. Use “Add information” to record what you want to share.
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {groups.map((group) => (
        <section key={group.type} aria-labelledby={`facts-${group.type}`}>
          <div className="flex items-center gap-2">
            <h3 id={`facts-${group.type}`} className="text-sm font-semibold text-foreground">
              {factTypeLabel(group.type)}
            </h3>
            <Badge variant="muted">{group.facts.length}</Badge>
          </div>
          <ul className="mt-2 space-y-2">
            {group.facts.map((fact) => (
              <FactItem key={fact.id} fact={fact} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function FactItem({ fact }: { fact: PatientFact }) {
  const value = factValueLabel(fact);
  const onset = fact.onset_date;
  const measuredAt = fact.measured_at;

  return (
    <li className="rounded-md border border-border bg-card p-3.5 shadow-card">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-medium text-foreground">
          {fact.display ?? 'Unnamed entry'}
          {value ? <span className="font-normal text-muted-foreground"> — {value}</span> : null}
        </p>
        {fact.status && fact.status !== 'UNKNOWN' ? (
          <Badge variant="secondary">{fact.status.toLowerCase()}</Badge>
        ) : null}
      </div>
      <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
        <div className="inline-flex gap-1.5">
          <dt className="sr-only">Source</dt>
          <dd>{sourceLabel(fact.source)}</dd>
        </div>
        {onset ? (
          <div className="inline-flex gap-1.5">
            <dt className="text-muted-foreground/80">Onset</dt>
            <dd>{formatDate(onset)}</dd>
          </div>
        ) : null}
        {measuredAt ? (
          <div className="inline-flex gap-1.5">
            <dt className="text-muted-foreground/80">Measured</dt>
            <dd>{formatDate(measuredAt)}</dd>
          </div>
        ) : null}
        <div className="inline-flex gap-1.5">
          <dt className="text-muted-foreground/80">Recorded</dt>
          <dd>{formatDate(fact.recorded_at)}</dd>
        </div>
      </dl>
    </li>
  );
}
