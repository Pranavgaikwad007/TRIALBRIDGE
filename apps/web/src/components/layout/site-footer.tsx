import Link from 'next/link';

import { Logo } from '@/components/brand/logo';
import { CLINICAL_SAFETY_DISCLAIMER } from '@/lib/api/config';

const FOOTER_LINKS: { title: string; links: { href: string; label: string }[] }[] = [
  {
    title: 'Discover',
    links: [
      { href: '/trials', label: 'Clinical trials' },
      { href: '/how-it-works', label: 'How it works' },
      { href: '/app/dashboard', label: 'Patient dashboard' },
      { href: '/app/profile/onboarding', label: 'Build a profile' },
    ],
  },
  {
    title: 'Trust',
    links: [
      { href: '/privacy', label: 'Privacy & safety' },
      { href: '/about', label: 'About TrialBridge' },
      { href: '/how-it-works#sources', label: 'Data sources' },
      { href: '/how-it-works#limitations', label: 'Limitations' },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-border bg-secondary/40">
      <div className="container py-12">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr]">
          <div className="space-y-4">
            <Logo />
            <p className="max-w-sm text-sm text-muted-foreground">
              Bridging patients and clinical research through intelligent discovery. TrialBridge
              helps people find and understand potentially relevant clinical trials from public
              registries.
            </p>
          </div>
          {FOOTER_LINKS.map((group) => (
            <nav key={group.title} aria-label={group.title} className="space-y-3">
              <h2 className="text-sm font-semibold text-foreground">{group.title}</h2>
              <ul className="space-y-2">
                {group.links.map((link) => (
                  <li key={link.href}>
                    <Link
                      href={link.href}
                      className="text-sm text-muted-foreground transition-colors hover:text-foreground"
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>

        <div className="mt-10 space-y-4 border-t border-border pt-6">
          <p className="text-xs leading-relaxed text-muted-foreground">{CLINICAL_SAFETY_DISCLAIMER}</p>
          <p className="text-xs leading-relaxed text-muted-foreground">
            TrialBridge is a clinical trial discovery and information-support platform. It is not a
            medical diagnosis tool, not a clinical eligibility authority and not a medical device.
            Registry recruitment status does not confirm hospital-level participant availability.
          </p>
          <p className="text-xs text-muted-foreground">
            &copy; {new Date().getFullYear()} TrialBridge. Development build — synthetic data only.
          </p>
        </div>
      </div>
    </footer>
  );
}
