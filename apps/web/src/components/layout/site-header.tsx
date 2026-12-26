'use client';

import { ArrowRight, Menu, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import * as React from 'react';

import { LogoLink } from '@/components/brand/logo';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

const PUBLIC_NAV = [
  { href: '/', label: 'Home' },
  { href: '/trials', label: 'Discover Trials' },
  { href: '/how-it-works', label: 'How It Works' },
  { href: '/about', label: 'About Us' },
  { href: '/about#contact', label: 'Contact' },
];

export function SiteHeader() {
  const t = useTranslations();
  const pathname = usePathname();
  const isHome = pathname === '/';
  const [open, setOpen] = React.useState(false);
  const [scrolled, setScrolled] = React.useState(false);

  React.useEffect(() => {
    setOpen(false);
  }, [pathname]);

  React.useEffect(() => {
    function onScroll() {
      setScrolled(window.scrollY > 36);
    }
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // On the landing page hero, float seamlessly on royal blue until scrolled.
  const onHero = isHome && !scrolled && !open;

  return (
    <header
      className={cn(
        'z-40 w-full transition-all duration-300',
        isHome ? 'fixed top-0 left-0 right-0' : 'sticky top-0',
        onHero
          ? 'border-b border-white/10 bg-[#1540CC]/80 backdrop-blur-md'
          : 'border-b border-border/80 bg-white/95 shadow-[0_1px_12px_rgb(10_19_40_/_0.04)] backdrop-blur-md',
      )}
    >
      <div className="container flex h-[72px] items-center justify-between gap-4">
        <LogoLink inverted={onHero} className="shrink-0" />

        <nav aria-label="Primary" className="hidden items-center gap-0.5 lg:flex">
          {PUBLIC_NAV.map((item) => {
            const isActive =
              item.href === '/'
                ? pathname === '/'
                : !item.href.includes('#') &&
                  (pathname === item.href || pathname.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? 'page' : undefined}
                className={cn(
                  'whitespace-nowrap rounded-full px-3.5 py-2 text-[13.5px] font-medium transition-colors',
                  onHero
                    ? isActive
                      ? 'bg-white/15 text-white'
                      : 'text-white/85 hover:bg-white/10 hover:text-white'
                    : isActive
                      ? 'bg-primary-muted text-primary'
                      : 'text-muted-foreground hover:bg-secondary hover:text-foreground',
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden shrink-0 items-center gap-2.5 lg:flex">
          <Link
            href="/login"
            className={cn(
              'whitespace-nowrap rounded-full px-4 py-2 text-[13.5px] font-medium transition-colors',
              onHero
                ? 'border border-white/25 text-white hover:bg-white/10'
                : 'border border-border bg-white text-foreground hover:bg-secondary',
            )}
          >
            Login
          </Link>
          <Button
            asChild
            size="sm"
            className={cn(
              'h-9 whitespace-nowrap rounded-full px-4 text-[13.5px] font-medium shadow-sm transition-all',
              onHero
                ? 'bg-white text-royal-night hover:bg-white/90'
                : 'bg-royal-night text-white hover:bg-royal-night/90',
            )}
          >
            <Link href="/register">
              Get Started
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </div>

        <button
          type="button"
          className={cn(
            'inline-flex size-10 items-center justify-center rounded-full transition-colors lg:hidden',
            onHero ? 'text-white hover:bg-white/15' : 'text-foreground hover:bg-secondary',
          )}
          aria-expanded={open}
          aria-controls="mobile-nav"
          aria-label={open ? t('close') : t('open')}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </div>

      {open ? (
        <div
          id="mobile-nav"
          className="border-t border-border bg-white shadow-raised lg:hidden"
        >
          <nav aria-label="Mobile" className="container flex flex-col gap-0.5 py-4">
            {PUBLIC_NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="rounded-xl px-3 py-2.5 text-sm font-medium text-foreground hover:bg-secondary"
              >
                {item.label}
              </Link>
            ))}
            <Link
              href="/centres"
              className="rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-foreground"
            >
              Research Centres
            </Link>
            <Link
              href="/privacy"
              className="rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-foreground"
            >
              Privacy &amp; Safety
            </Link>
            <Link
              href="/app/account"
              className="rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-foreground"
            >
              {t('account')}
            </Link>
            <Link
              href="/app/dashboard"
              className="rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-foreground"
            >
              {t('dashboard')}
            </Link>
            <div className="mt-3 grid grid-cols-2 gap-2 border-t border-border pt-4">
              <Button asChild variant="outline" className="rounded-full">
                <Link href="/login">Login</Link>
              </Button>
              <Button
                asChild
                className="rounded-full bg-royal-night text-white hover:bg-royal-night/90"
              >
                <Link href="/register">Get Started</Link>
              </Button>
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
