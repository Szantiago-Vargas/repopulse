# syntax=docker/dockerfile:1
# RepoPulse frontend (SvelteKit + TypeScript + TailwindCSS, adapter-node).
# Build context = repository root.
#   docker build -f frontend/Dockerfile -t repopulse-frontend .

# ----------------------------- builder -----------------------------
FROM node:22-slim AS builder
WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./

# Public base URL of the backend API, baked in at build time.
ARG PUBLIC_API_BASE_URL=http://localhost:8000
ENV PUBLIC_API_BASE_URL=${PUBLIC_API_BASE_URL}

RUN npm run build

# ----------------------------- runtime -----------------------------
FROM node:22-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY --from=builder /app/build ./build
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json

USER node
ENV HOST=0.0.0.0 PORT=3000
EXPOSE 3000

CMD ["node", "build"]
