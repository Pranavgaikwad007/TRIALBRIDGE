import type { Metadata, Viewport } from 'next';
import { Inter, Newsreader } from 'next/font/google';

import './globals.css';
import { Providers } from './providers';

const inter = Inter({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-sans',
  display: 'swap',
});

const newsreader = Newsreader({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  style: ['normal', 'italic'],
  variable: '--font-serif',
  display: 'swap',
});

export const metadata: Metadata = {
  title: {
    default: 'TrialBridge — Discover Clinical Trials. Find Your Possibilities.',
    template: '%s · TrialBridge',
  },
  description:
    'An AI-powered platform that helps patients discover potentially relevant clinical trials through intelligent search and explainable eligibility matching.',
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
  themeColor: '#1A4AE2',
  width: 'device-width',
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${newsreader.variable}`}>
      <body className="min-h-dvh bg-background font-sans text-foreground">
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
