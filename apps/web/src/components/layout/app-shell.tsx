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
  Sparkles,
  UserRound,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { cn } from '@/lib/utils';

const APP_NAV_GROUPS = [
  {
    label: 'Patient Workspace',
    items: [
      { href: '/app/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { href: '/app/profile', label: 'Patient profile', icon: UserRound },
      { href: '/app/medical', label: 'Medical information', icon: ClipboardList },
      { href: '/app/matches', label: 'Matching results', icon: Sparkles },
      { href: '/app/enquiries', label: 'Enquiries', icon: MessageSquare },
      { href: '/app/saved', label: 'Saved trials', icon: Bookmark },
      { href: '/trials', label: 'Trial discovery', icon: Search },
    ],
  },
  {
    label: 'Network & System',
    items: [
      { href: '/app/institution', label: 'Research centre', icon: Building2 },
      { href: '/app/admin', label: 'Admin ops', icon: ShieldCheck },
      { href: '/app/settings', label: 'Settings', icon: Settings },
    ],
  },
];

const APP_NAV = APP_NAV_GROUPS.flatMap((group) => group.items);

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-64 shrink-0 border-r border-border bg-white lg:block">
      <div className="sticky top-[72px] flex h-[calc(100vh-72px)] flex-col gap-6 overflow-y-auto px-4 py-6">
        {APP_NAV_GROUPS.map((group) => (
          <div key={group.label} className="space-y-1">
            <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
              {group.label}
            </p>
            {group.items.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? 'page' : undefined}
                  className={cn(
                    'flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all',
                    active
                      ? 'bg-primary-muted text-primary shadow-[inset_0_0_0_1px_hsl(var(--primary)/0.14)]'
                      : 'text-muted-foreground hover:bg-secondary hover:text-foreground',
                  )}
                >
                  <Icon
                    className={cn('size-4 shrink-0', active ? 'text-primary' : 'opacity-75')}
                    aria-hidden="true"
                  />
                  {item.label}
                </Link>
              );
            })}
          </div>
        ))}
      </div>
    </aside>
  );
}

/** Horizontal, scrollable nav for small screens inside the app area. */
export function AppMobileNav() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Patient workspace"
      className="border-b border-border bg-white lg:hidden"
    >
      <div className="flex gap-1.5 overflow-x-auto px-3 py-2.5">
        {APP_NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'flex shrink-0 items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors',
                active
                  ? 'bg-primary-muted text-primary ring-1 ring-primary/15'
                  : 'text-muted-foreground hover:bg-secondary hover:text-foreground',
              )}
            >
              <Icon className="size-3.5" aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
