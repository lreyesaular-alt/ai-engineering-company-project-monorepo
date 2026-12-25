FROM node:22-bookworm-slim AS builder

WORKDIR /app

COPY uis/backoffice/package.json uis/backoffice/package-lock.json ./
RUN npm ci

COPY uis/backoffice/ ./

ARG NEXT_PUBLIC_API_URL=http://127.0.0.1:8004
ARG NEXT_PUBLIC_TELEMETRY_ENDPOINT=http://127.0.0.1:8004/telemetry/events

ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_TELEMETRY_ENDPOINT=$NEXT_PUBLIC_TELEMETRY_ENDPOINT
ENV NEXT_TELEMETRY_DISABLED=1

RUN npm run build
RUN npm prune --omit=dev

FROM node:22-bookworm-slim

WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=builder --chown=node:node /app /app

USER node

EXPOSE 3000

CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0"]
