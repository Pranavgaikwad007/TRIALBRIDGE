'use client';

import { Globe } from 'lucide-react';
import { NextIntlClientProvider, useTranslations } from 'next-intl';
import * as React from 'react';

import { cn } from '@/lib/utils';

export type Locale = 'en' | 'hi' | 'mr';
const messages = {
  en: { language: 'Language', searchLabel: 'Describe the clinical trial you are looking for', placeholder: 'e.g. clinical trials for Type 2 diabetes', explore: 'Explore Clinical Trials', source: 'Original registry text', trials: 'Clinical Trials', centres: 'Research Centres', how: 'How it works', about: 'About', privacy: 'Privacy & safety', login: 'Sign in', account: 'Account', dashboard: 'Dashboard', open: 'Open menu', close: 'Close menu' },
  hi: { language: 'भाषा', searchLabel: 'जिस क्लिनिकल ट्रायल को खोज रहे हैं उसका वर्णन करें', placeholder: 'जैसे टाइप 2 मधुमेह के लिए क्लिनिकल ट्रायल', explore: 'क्लिनिकल ट्रायल खोजें', source: 'मूल रजिस्ट्री पाठ', trials: 'क्लिनिकल ट्रायल', centres: 'अनुसंधान केंद्र', how: 'यह कैसे काम करता है', about: 'परिचय', privacy: 'गोपनीयता और सुरक्षा', login: 'साइन इन', account: 'खाता', dashboard: 'डैशबोर्ड', open: 'मेनू खोलें', close: 'मेनू बंद करें' },
  mr: { language: 'भाषा', searchLabel: 'तुम्ही शोधत असलेल्या क्लिनिकल चाचणीचे वर्णन करा', placeholder: 'उदा. टाइप 2 मधुमेहासाठी क्लिनिकल चाचण्या', explore: 'क्लिनिकल चाचण्या शोधा', source: 'मूळ नोंदणी मजकूर', trials: 'क्लिनिकल चाचण्या', centres: 'संशोधन केंद्रे', how: 'हे कसे कार्य करते', about: 'आमच्याबद्दल', privacy: 'गोपनीयता आणि सुरक्षितता', login: 'साइन इन', account: 'खाते', dashboard: 'डॅशबोर्ड', open: 'मेनू उघडा', close: 'मेनू बंद करा' },
};
const LocaleContext = React.createContext<{ locale: Locale; setLocale: (locale: Locale) => void }>({ locale: 'en', setLocale: () => {} });

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, updateLocale] = React.useState<Locale>('en');
  React.useEffect(() => {
    const saved = localStorage.getItem('trialbridge-locale');
    if (saved === 'en' || saved === 'hi' || saved === 'mr') updateLocale(saved);
  }, []);
  React.useEffect(() => { document.documentElement.lang = locale; }, [locale]);
  const setLocale = (value: Locale) => { updateLocale(value); localStorage.setItem('trialbridge-locale', value); };
  return <LocaleContext.Provider value={{ locale, setLocale }}>
    <NextIntlClientProvider locale={locale} messages={messages[locale]} timeZone="Asia/Kolkata">
      {children}
    </NextIntlClientProvider>
  </LocaleContext.Provider>;
}

export function LanguageSelector({
  inverted = false,
  className,
}: {
  inverted?: boolean;
  className?: string;
} = {}) {
  const { locale, setLocale } = React.useContext(LocaleContext);
  const t = useTranslations();
  return (
    <label
      className={cn(
        'inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
        inverted
          ? 'border-white/15 bg-white/5 text-slate-300'
          : 'border-border bg-card text-muted-foreground',
        className,
      )}
    >
      <Globe className="size-3.5 shrink-0 opacity-80" aria-hidden="true" />
      <span>{t('language')}</span>
      <select
        value={locale}
        onChange={(event) => setLocale(event.target.value as Locale)}
        className={cn(
          'cursor-pointer rounded bg-transparent pr-1 text-xs font-medium outline-none',
          inverted ? 'text-white [&>option]:text-slate-900' : 'text-foreground',
        )}
      >
        <option value="en">English</option>
        <option value="hi">हिन्दी</option>
        <option value="mr">मराठी</option>
      </select>
    </label>
  );
}
