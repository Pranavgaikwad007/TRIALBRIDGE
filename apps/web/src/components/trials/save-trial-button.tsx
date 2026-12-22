'use client';

import { Bookmark, BookmarkCheck } from 'lucide-react';

import { Button, type ButtonProps } from '@/components/ui/button';
import { useSavedTrials, type SavedTrial } from '@/lib/hooks/use-saved-trials';
import { cn } from '@/lib/utils';

/** The subset of trial fields needed to bookmark a trial locally. */
export type SavableTrial = Omit<SavedTrial, 'savedAt'>;

/**
 * Toggle a trial in the browser-local saved list.
 *
 * The backend has no saved-trials endpoint, so persistence is local. A screen
 * reader announces the state via `aria-pressed` and a descriptive label.
 */
export function SaveTrialButton({
  trial,
  variant = 'outline',
  size = 'sm',
  className,
  showLabel = true,
}: {
  trial: SavableTrial;
  variant?: ButtonProps['variant'];
  size?: ButtonProps['size'];
  className?: string;
  showLabel?: boolean;
}) {
  const { isSaved, saveTrial, removeTrial } = useSavedTrials();
  const saved = isSaved(trial.registrySource, trial.registryId);

  function toggle() {
    if (saved) {
      removeTrial(`${trial.registrySource}:${trial.registryId}`);
    } else {
      saveTrial({ ...trial, savedAt: new Date().toISOString() });
    }
  }

  return (
    <Button
      type="button"
      variant={variant}
      size={size}
      className={cn(className)}
      onClick={toggle}
      aria-pressed={saved}
      aria-label={saved ? 'Remove trial from saved trials' : 'Save trial'}
    >
      {saved ? (
        <BookmarkCheck className="text-primary" aria-hidden="true" />
      ) : (
        <Bookmark aria-hidden="true" />
      )}
      {showLabel ? <span>{saved ? 'Saved' : 'Save'}</span> : null}
    </Button>
  );
}
