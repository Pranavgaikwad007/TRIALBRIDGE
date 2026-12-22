# TrialBridge Web — multi-stage Dockerfile
# Stage 1: install dependencies
# Stage 2: build Next.js application
# Stage 3: lean runtime image (non-root)
#
# Build args:
#   NODE_VERSION        — Node.js version (default 20)
#   NEXT_PUBLIC_API_BASE_URL — optional; baked into the client bundle at build time

ARG NODE_VERSION=20.19.1

# ---------------------------------------------------------------------------
# Stage 1 – dependency installer
# ---------------------------------------------------------------------------
FROM node:${NODE_VERSION}-slim AS deps

WORKDIR /app

# Copy lockfile + manifest first for layer caching.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev=false

# ---------------------------------------------------------------------------
# Stage 2 – builder
# ---------------------------------------------------------------------------
FROM node:${NODE_VERSION}-slim AS builder

ARG NEXT_PUBLIC_API_BASE_URL=""

WORKDIR /app

# Copy deps from previous stage.
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# Bake public env vars into the bundle at build time (they are exposed to the browser).
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production

RUN npm run build

# ---------------------------------------------------------------------------
# Stage 3 – runtime image
# ---------------------------------------------------------------------------
FROM node:${NODE_VERSION}-slim AS runtime

ARG APP_VERSION=0.1.0

LABEL org.opencontainers.image.title="TrialBridge Web" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="TrialBridge patient-facing Next.js application" \
      org.opencontainers.image.source="https://github.com/Pranavgaikwad007/TRIALBRIDGE"

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

WORKDIR /app

# Only copy what Next.js needs to run standalone output.
# (next.config.mjs must enable `output: 'standalone'` for this to work;
#  see the note in next.config.mjs.)
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

RUN groupadd --gid 1001 nodejs && \
    useradd --uid 1001 --gid nodejs --no-create-home --shell /sbin/nologin nextjs && \
    chown -R nextjs:nodejs /app

USER nextjs

EXPOSE 3000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD node -e "const http=require('http'); \
        const req=http.request({hostname:'127.0.0.1',port:3000,path:'/',timeout:4000}, \
        (r)=>process.exit(r.statusCode<500?0:1)); \
        req.on('error',()=>process.exit(1)); req.end();"

CMD ["node", "server.js"]
