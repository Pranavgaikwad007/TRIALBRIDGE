import type { Metadata, Viewport } from 'next';

import './globals.css';
import { Providers } from './providers';

export const metadata: Metadata = {
  title: {
    default: 'TrialBridge — Find clinical trials, discover possibilities',
    template: '%s · TrialBridge',
  },
  description:
    'TrialBridge helps people discover potentially relevant clinical trials through intelligent search and explainable matching against public registry data.',
  applicationName: 'TrialBridge',
  keywords: [
    'clinical trials',
    'clinical research',
    'patient matching',
    'trial discovery',
    'registry',
  ],
  robots: { index: true, follow: true },
  icons: {
    icon: '/icon.svg',
    shortcut: '/icon.svg',
  },
  openGraph: {
    title: 'TrialBridge — Bridging patients and clinical research',
    description:
      'Discover potentially relevant clinical trials through intelligent search and explainable matching.',
    siteName: 'TrialBridge',
    type: 'website',
  },
};

export const viewport: Viewport = {
  themeColor: '#0b4f63',
  width: 'device-width',
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-dvh bg-background">
        <a
          href="#main-content"
          className="sr-only-focusable absolute left-4 top-4 z-50 rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
        >
          Skip to main content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
