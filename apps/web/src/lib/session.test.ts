import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  EMPTY_SESSION,
  clearSession,
  getSession,
  setApiKey,
  setPatientId,
  subscribeSession,
} from '@/lib/session';
import { PATIENT_KEY_STORAGE } from '@/lib/api/config';

const PATIENT_ID_STORAGE = 'trialbridge.patient_id';

describe('patient session', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    window.localStorage.clear();
  });

  it('starts empty and reports a stable snapshot', () => {
    expect(getSession()).toEqual(EMPTY_SESSION);
    expect(getSession()).toBe(getSession());
  });

  it('stores both fields in sessionStorage, not localStorage', () => {
    setApiKey('key-123');
    setPatientId('profile-1');

    expect(window.sessionStorage.getItem(PATIENT_KEY_STORAGE)).toBe('key-123');
    expect(window.sessionStorage.getItem(PATIENT_ID_STORAGE)).toBe('profile-1');
    // Nothing is persisted across sessions on a shared device.
    expect(window.localStorage.getItem(PATIENT_KEY_STORAGE)).toBeNull();
    expect(window.localStorage.getItem(PATIENT_ID_STORAGE)).toBeNull();
  });

  it('returns a new snapshot object only when a value changes', () => {
    setApiKey('a');
    const first = getSession();
    expect(getSession()).toBe(first);

    setApiKey('b');
    const second = getSession();
    expect(second).not.toBe(first);
    expect(second.apiKey).toBe('b');
  });

  it('clears both fields on disconnect', () => {
    setApiKey('a');
    setPatientId('p');
    clearSession();
    expect(getSession()).toEqual(EMPTY_SESSION);
  });

  it('notifies subscribers for a change in either field', () => {
    const listener = vi.fn();
    const unsubscribe = subscribeSession(listener);

    setApiKey('a');
    setPatientId('p');
    expect(listener).toHaveBeenCalledTimes(2);

    unsubscribe();
    setApiKey(null);
    expect(listener).toHaveBeenCalledTimes(2);
  });
});
