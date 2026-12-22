import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { LanguageSelector, LocaleProvider } from '@/lib/i18n';

describe('language selection', () => {
  it('changes the interface language and remembers the preference', () => {
    localStorage.clear();
    render(<LocaleProvider><LanguageSelector /></LocaleProvider>);
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'mr' } });
    expect(screen.getByText('भाषा')).toBeTruthy();
    expect(localStorage.getItem('trialbridge-locale')).toBe('mr');
  });
});
