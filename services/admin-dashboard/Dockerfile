FROM node:26-bookworm-slim AS base
ENV PNPM_HOME="/pnpm"
ENV PATH="$PNPM_HOME:$PATH"
RUN npm install -g corepack@latest && corepack enable

FROM base AS deps
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY services/admin-dashboard/package.json ./services/admin-dashboard/package.json
COPY services/admin-pulse-bos/package.json ./services/admin-pulse-bos/package.json
COPY services/elizaos-plugin-conxian/package.json ./services/elizaos-plugin-conxian/package.json
COPY packages/cli/package.json ./packages/cli/package.json
COPY scripts/check-dependency-consistency.mjs ./scripts/check-dependency-consistency.mjs
RUN node scripts/check-dependency-consistency.mjs && pnpm --version && pnpm install --frozen-lockfile --filter admin-dashboard...

FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY --from=deps /app/services/admin-dashboard/node_modules ./services/admin-dashboard/node_modules
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY services/admin-dashboard ./services/admin-dashboard
RUN pnpm --filter admin-dashboard build

FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/services/admin-dashboard/public ./services/admin-dashboard/public
COPY --from=builder /app/services/admin-dashboard/.next/standalone ./
COPY --from=builder /app/services/admin-dashboard/.next/static ./services/admin-dashboard/.next/static

EXPOSE 3001
ENV PORT=3001
ENV HOSTNAME="0.0.0.0"

WORKDIR /app/services/admin-dashboard
CMD ["node", "server.js"]
