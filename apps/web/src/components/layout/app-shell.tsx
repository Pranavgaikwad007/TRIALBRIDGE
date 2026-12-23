'use client';

import {
  Bookmark,
  Building2,
  ClipboardList,
  LayoutDashboard,
  MessageSquare,
  Search,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserRound,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { cn } from '@/lib/utils';

const APP_NAV = [
  { href: '/app/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/app/profile', label: 'Patient profile', icon: UserRound },
  { href: '/app/medical', label: 'Medical information', icon: ClipboardList },
  { href: '/app/matches', label: 'Matching results', icon: Sparkles },
  { href: '/app/enquiries', label: 'Enquiries', icon: MessageSquare },
  { href: '/app/saved', label: 'Saved trials', icon: Bookmark },
  { href: '/trials', label: 'Trial discovery', icon: Search },
  { href: '/app/institution', label: 'Research centre', icon: Building2 },
  { href: '/app/admin', label: 'Admin ops', icon: ShieldCheck },
  { href: '/app/settings', label: 'Settings', icon: Settings },
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 border-r border-border bg-card lg:block">
      <div className="sticky top-16 flex h-[calc(100vh-4rem)] flex-col gap-1 overflow-y-auto p-4">
        <p className="flex items-center gap-2 px-2 pb-2 pt-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          <SlidersHorizontal className="size-3.5" aria-hidden="true" />
          Patient workspace
        </p>
        {APP_NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground',
                active && 'bg-primary-muted text-primary',
              )}
            >
              <Icon className="size-4" aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </div>
    </aside>
  );
}

/** Horizontal, scrollable nav for small screens inside the app area. */
export function AppMobileNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Patient workspace" className="border-b border-border bg-card lg:hidden">
      <div className="flex gap-1 overflow-x-auto px-3 py-2">
        {APP_NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'flex shrink-0 items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary',
                active && 'bg-primary-muted text-primary',
              )}
            >
              <Icon className="size-4" aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
