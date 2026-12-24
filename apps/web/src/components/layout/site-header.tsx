'use client';

import { Menu, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import * as React from 'react';

import { LogoLink } from '@/components/brand/logo';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

const PUBLIC_NAV = [
  { href: '/trials', label: 'trials' },
  { href: '/centres', label: 'centres' },
  { href: '/how-it-works', label: 'how' },
  { href: '/about', label: 'about' },
  { href: '/privacy', label: 'privacy' },
];

export function SiteHeader() {
  const t = useTranslations();
  const pathname = usePathname();
  const [open, setOpen] = React.useState(false);

  React.useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur supports-[backdrop-filter]:bg-background/70">
      <div className="container flex h-16 items-center justify-between gap-4">
        <div className="flex items-center gap-6">
          <LogoLink />
          <nav aria-label="Primary" className="hidden items-center gap-1 lg:flex">
            {PUBLIC_NAV.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? 'page' : undefined}
                  className={cn(
                    'whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground',
                    active && 'text-foreground',
                  )}
                >
                  {t(item.label)}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="hidden shrink-0 items-center gap-2 lg:flex">
          <Button asChild variant="ghost" size="sm">
            <Link href="/login">{t('login')}</Link>
          </Button>
          <Button asChild variant="ghost" size="sm">
            <Link href="/app/account">{t('account')}</Link>
          </Button>
          <Button asChild size="sm">
            <Link href="/trials">{t('explore')}</Link>
          </Button>
        </div>

        <button
          type="button"
          className="inline-flex size-10 items-center justify-center rounded-md text-foreground lg:hidden"
          aria-expanded={open}
          aria-controls="mobile-nav"
          aria-label={open ? t('close') : t('open')}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </div>

      {open ? (
        <div id="mobile-nav" className="border-t border-border bg-background lg:hidden">
          <nav aria-label="Mobile" className="container flex flex-col py-3">
            {PUBLIC_NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="rounded-md px-2 py-3 text-sm font-medium text-foreground hover:bg-secondary"
              >
                {t(item.label)}
              </Link>
            ))}
            <div className="mt-2 flex flex-col gap-2 pb-2">
              <Button asChild variant="outline">
                <Link href="/login">{t('login')}</Link>
              </Button>
              <Button asChild variant="outline">
                <Link href="/app/account">{t('account')}</Link>
              </Button>
              <Button asChild variant="outline">
                <Link href="/app/dashboard">{t('dashboard')}</Link>
              </Button>
              <Button asChild>
                <Link href="/trials">{t('explore')}</Link>
              </Button>
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
