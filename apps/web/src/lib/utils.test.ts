import { describe, expect, it } from 'vitest';

import { cn, formatDate, formatDateTime, humanizeEnum, toQueryString, truncate } from '@/lib/utils';

describe('toQueryString', () => {
  it('drops empty, null and undefined values', () => {
    expect(toQueryString({ a: 'x', b: '', c: null, d: undefined, e: 0 })).toBe('?a=x&e=0');
  });

  it('returns an empty string when nothing remains', () => {
    expect(toQueryString({ a: undefined, b: '' })).toBe('');
  });

  it('serialises booleans', () => {
    expect(toQueryString({ use_llm: false })).toBe('?use_llm=false');
  });
});

describe('formatting helpers', () => {
  it('formats ISO dates and falls back safely', () => {
    expect(formatDate('2025-03-01')).toMatch(/2025/);
    expect(formatDate(null)).toBe('Not reported');
    expect(formatDate('not-a-date')).toBe('not-a-date');
  });

  it('includes a time component for date-times', () => {
    expect(formatDateTime('2025-03-01T10:30:00Z')).toMatch(/2025/);
    expect(formatDateTime(undefined)).toBe('Not reported');
  });

  it('humanises enum values', () => {
    expect(humanizeEnum('ACTIVE_NOT_RECRUITING')).toBe('Active Not Recruiting');
    expect(humanizeEnum(null)).toBe('Unknown');
  });

  it('truncates on a word boundary and never exceeds the limit by surprise', () => {
    const text = 'alpha beta gamma delta epsilon zeta eta theta iota kappa';
    const result = truncate(text, 20);
    expect(result.endsWith('…')).toBe(true);
    expect(result.length).toBeLessThanOrEqual(21);
    expect(truncate('short', 20)).toBe('short');
  });

  it('merges conditional classes', () => {
    expect(cn('p-2', false && 'hidden', 'text-sm')).toBe('p-2 text-sm');
  });
});
