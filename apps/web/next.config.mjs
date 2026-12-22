/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  eslint: {
    // Linting is run explicitly via `npm run lint`; keep production builds focused.
    ignoreDuringBuilds: false,
  },
  async rewrites() {
    // Optional same-origin proxy to the backend. When NEXT_PUBLIC_API_BASE_URL is
    // not set, the browser calls `/api/proxy/*`, which the Next.js server forwards
    // to TRIALBRIDGE_API_ORIGIN. This avoids CORS entirely in development.
    const origin = process.env.TRIALBRIDGE_API_ORIGIN ?? 'http://localhost:8000';
    return [
      {
        source: '/api/proxy/:path*',
        destination: `${origin}/:path*`,
      },
    ];
  },
};

export default nextConfig;
