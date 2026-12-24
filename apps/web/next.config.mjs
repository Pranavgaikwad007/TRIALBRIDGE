/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Enable standalone output so the production Docker image only copies the
  // minimal server bundle (server.js + node_modules snapshot) rather than the
  // full node_modules tree.  Required by apps/web/Dockerfile stage 3.
  output: 'standalone',
  eslint: {
    // Linting is run explicitly via `npm run lint`; keep production builds focused.
    ignoreDuringBuilds: false,
  },
  async rewrites() {
    // Optional same-origin proxy to the backend. When NEXT_PUBLIC_API_BASE_URL is
    // not set, the browser calls `/api/proxy/*`, which the Next.js server forwards
    // to TRIALBRIDGE_API_ORIGIN. Using this proxy in production (e.g. on Vercel)
    // keeps cookies and CSRF tokens same-origin so third-party cookie blocking
    // never breaks authentication.
    const origin = (process.env.TRIALBRIDGE_API_ORIGIN ?? 'http://localhost:8000').replace(
      /\/+$/,
      '',
    );
    return [
      {
        source: '/api/proxy/:path*',
        destination: `${origin}/:path*`,
      },
      {
        // Prevent 404s from browsers requesting /favicon.ico directly.
        source: '/favicon.ico',
        destination: '/icon.svg',
      },
    ];
  },
};

export default nextConfig;
