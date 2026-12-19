FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS base
WORKDIR /srv
ENV NEXT_TELEMETRY_DISABLED=1 COREPACK_ENABLE_DOWNLOAD_PROMPT=0 APP_MODE=demo
FROM base AS build
COPY package.json pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
COPY next.config.mjs tsconfig.json postcss.config.mjs ./
COPY public public
COPY src src
RUN --network=none TT_STANDALONE=1 pnpm build
FROM base
COPY --chown=10001:10001 --from=build /srv/.next/standalone ./
COPY --chown=10001:10001 --from=build /srv/.next/static .next/static
COPY --chown=10001:10001 --from=build /srv/public public
ENV HOSTNAME=0.0.0.0 PORT=3000 NODE_ENV=production
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 10001:10001
CMD ["node","server.js"]
