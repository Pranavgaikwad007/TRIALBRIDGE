import type { Config } from 'tailwindcss';

/**
 * TrialBridge design system — Premium Clinical-Tech UI.
 *
 * Inspired by high-contrast editorial SaaS aesthetics: crisp porcelain white
 * surfaces, rich royal blue & deep obsidian-navy anchors, soft sky-blue tints,
 * restrained turquoise accents for AI/clinical signals, meadow-green landscape
 * notes, elegant serif display headings, and clean modern sans-serif UI text.
 *
 * All semantic colours resolve from CSS variables (`src/app/globals.css`).
 */
const config: Config = {
  darkMode: ['class'],
  content: [
    './src/app/**/*.{ts,tsx}',
    './src/components/**/*.{ts,tsx}',
    './src/lib/**/*.{ts,tsx}',
  ],
  theme: {
    container: {
      center: true,
      padding: {
        DEFAULT: '1rem',
        sm: '1.5rem',
        lg: '2rem',
      },
      screens: {
        '2xl': '1280px',
      },
    },
    extend: {
      colors: {
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
          muted: 'hsl(var(--primary-muted))',
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))',
          soft: 'hsl(var(--accent-soft))',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))',
        },
        card: {
          DEFAULT: 'hsl(var(--card))',
          foreground: 'hsl(var(--card-foreground))',
        },
        popover: {
          DEFAULT: 'hsl(var(--popover))',
          foreground: 'hsl(var(--popover-foreground))',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))',
        },
        // Brand palette helpers for editorial sections & hero
        royal: {
          DEFAULT: '#1A4AE2',
          deep: '#10329E',
          night: '#0A1328',
          soft: '#EEF3FE',
        },
        meadow: {
          DEFAULT: '#489835',
          soft: '#EAF6E6',
        },
        turquoise: {
          DEFAULT: '#14A39B',
          soft: '#E6F7F6',
        },
        // Outcome colours for the three-state evaluation system.
        match: {
          DEFAULT: 'hsl(var(--outcome-match))',
          soft: 'hsl(var(--outcome-match-soft))',
          foreground: 'hsl(var(--outcome-match-foreground))',
        },
        conflict: {
          DEFAULT: 'hsl(var(--outcome-conflict))',
          soft: 'hsl(var(--outcome-conflict-soft))',
          foreground: 'hsl(var(--outcome-conflict-foreground))',
        },
        unknown: {
          DEFAULT: 'hsl(var(--outcome-unknown))',
          soft: 'hsl(var(--outcome-unknown-soft))',
          foreground: 'hsl(var(--outcome-unknown-foreground))',
        },
      },
      borderRadius: {
        xl: 'calc(var(--radius) + 4px)',
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 4px)',
        sm: 'calc(var(--radius) - 6px)',
      },
      fontFamily: {
        sans: ['var(--font-sans)', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        serif: ['var(--font-serif)', 'Georgia', 'Cambria', 'Times New Roman', 'serif'],
      },
      boxShadow: {
        card: '0 1px 2px 0 rgb(10 19 40 / 0.04), 0 4px 16px -4px rgb(10 19 40 / 0.05)',
        raised: '0 12px 32px -8px rgb(10 19 40 / 0.12), 0 2px 8px -2px rgb(10 19 40 / 0.06)',
        overlay: '0 24px 64px -16px rgb(10 19 40 / 0.28)',
        editorial: '0 28px 70px -20px rgb(10 25 75 / 0.35), 0 0 0 1px rgb(255 255 255 / 0.18)',
      },
      keyframes: {
        'accordion-down': {
          from: { height: '0' },
          to: { height: 'var(--radix-accordion-content-height)' },
        },
        'accordion-up': {
          from: { height: 'var(--radix-accordion-content-height)' },
          to: { height: '0' },
        },
        'fade-in': {
          from: { opacity: '0', transform: 'translateY(8px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        'float-slow': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-4px)' },
        },
      },
      animation: {
        'accordion-down': 'accordion-down 0.2s ease-out',
        'accordion-up': 'accordion-up 0.2s ease-out',
        'fade-in': 'fade-in 0.5s cubic-bezier(0.22, 1, 0.36, 1) both',
        'float-slow': 'float-slow 6s ease-in-out infinite',
      },
    },
  },
  plugins: [require('tailwindcss-animate')],
};

export default config;
