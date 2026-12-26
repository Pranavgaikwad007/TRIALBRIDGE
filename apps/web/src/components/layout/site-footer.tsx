'use client';

import { ArrowUpRight, Mail, ShieldCheck } from 'lucide-react';
import Link from 'next/link';

import { Logo } from '@/components/brand/logo';
import { CLINICAL_SAFETY_DISCLAIMER } from '@/lib/api/config';
import { LanguageSelector } from '@/lib/i18n';

const FOOTER_GROUPS: { title: string; links: { href: string; label: string }[] }[] = [
  {
    title: 'Discover',
    links: [
      { href: '/trials', label: 'Discover Trials' },
      { href: '/centres', label: 'Research Centres' },
      { href: '/how-it-works', label: 'How It Works' },
      { href: '/app/matches', label: 'Eligibility Matching' },
    ],
  },
  {
    title: 'Workspace',
    links: [
      { href: '/app/dashboard', label: 'Patient Dashboard' },
      { href: '/app/profile/onboarding', label: 'Build a Profile' },
      { href: '/app/saved', label: 'Saved Trials' },
      { href: '/login', label: 'Sign In' },
    ],
  },
  {
    title: 'Trust & Info',
    links: [
      { href: '/about', label: 'About Us' },
      { href: '/privacy', label: 'Privacy & Safety' },
      { href: '/how-it-works#sources', label: 'Data Sources' },
      { href: '/about#contact', label: 'Contact' },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="relative overflow-hidden bg-royal-night text-slate-300">
      {/* Subtle atmospheric royal blue glow along top border */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-royal/70 to-transparent"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 h-48 w-[42rem] -translate-x-1/2 rounded-full bg-royal/20 blur-3xl"
      />

      <div className="container relative py-14 lg:py-16">
        <div className="grid gap-12 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div className="space-y-5">
            <Logo inverted />
            <p className="max-w-sm text-sm leading-relaxed text-slate-400">
              An AI-powered clinical trial discovery platform bringing public registry records
              together with explainable eligibility matching and transparent source links.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <a
                href="https://clinicaltrials.gov"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors hover:bg-white/10"
              >
                <ShieldCheck className="size-3.5 text-turquoise" aria-hidden="true" />
                ClinicalTrials.gov Source
                <ArrowUpRight className="size-3" aria-hidden="true" />
              </a>
              <Link
                href="/about#contact"
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors hover:bg-white/10"
              >
                <Mail className="size-3.5 text-sky-300" aria-hidden="true" />
                Contact
              </Link>
            </div>
            <div className="pt-1">
              <LanguageSelector inverted />
            </div>
          </div>

          {FOOTER_GROUPS.map((group) => (
            <nav key={group.title} aria-label={group.title} className="space-y-3.5">
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-white/90">
                {group.title}
              </h2>
              <ul className="space-y-2.5">
                {group.links.map((link) => (
                  <li key={link.href}>
                    <Link
                      href={link.href}
                      className="text-sm text-slate-400 transition-colors hover:text-white"
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>

        <div className="mt-12 space-y-3 border-t border-white/10 pt-8 text-xs leading-relaxed text-slate-400">
          <p>{CLINICAL_SAFETY_DISCLAIMER}</p>
          <p>
            TrialBridge is a clinical trial discovery and information-support platform. It is not a
            medical diagnosis tool, not a clinical eligibility authority, and not a medical device.
            Registry recruitment status does not confirm hospital-level participant availability.
          </p>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 text-slate-500">
            <p>&copy; {new Date().getFullYear()} TrialBridge. All rights reserved.</p>
            <p>Development build — public registry metadata &amp; synthetic profiles only.</p>
          </div>
        </div>
      </div>
    </footer>
  );
}
