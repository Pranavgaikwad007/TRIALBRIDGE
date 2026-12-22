import type { Config } from 'tailwindcss';

/**
 * TrialBridge design system.
 *
 * Premium healthcare SaaS direction: warm-white / soft-neutral backgrounds,
 * a deep teal-navy primary, restrained green accents, clear typography,
 * rounded-but-restrained corners and subtle shadows.
 *
 * All colours are exposed as CSS variables (`src/app/globals.css`) so components
 * consume semantic tokens rather than raw hex values.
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
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
      },
      fontFamily: {
        sans: ['var(--font-sans)', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px 0 rgb(15 42 58 / 0.04), 0 1px 3px 0 rgb(15 42 58 / 0.06)',
        raised: '0 4px 12px -2px rgb(15 42 58 / 0.08), 0 2px 6px -2px rgb(15 42 58 / 0.05)',
        overlay: '0 12px 32px -8px rgb(15 42 58 / 0.16)',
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
          from: { opacity: '0', transform: 'translateY(4px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
      },
      animation: {
        'accordion-down': 'accordion-down 0.2s ease-out',
        'accordion-up': 'accordion-up 0.2s ease-out',
        'fade-in': 'fade-in 0.3s ease-out both',
      },
    },
  },
  plugins: [require('tailwindcss-animate')],
};

export default config;
