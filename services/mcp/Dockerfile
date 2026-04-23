# beginlaw-mcp — korean-law-mcp Streamable HTTP 래퍼
# upstream 소스를 빌드 시 clone (Phase 1-A 부트스트랩; 이후 submodule/pin 전환 검토)

FROM node:20-alpine AS builder

ARG KLAW_REPO=https://github.com/chrisryugj/korean-law-mcp.git
ARG KLAW_REF=main

WORKDIR /app

RUN apk add --no-cache git \
 && git clone --depth 1 --branch "$KLAW_REF" "$KLAW_REPO" . \
 && npm ci \
 && npm run build \
 && npm prune --production

# --- runtime ---
FROM node:20-alpine

RUN addgroup -S appgroup && adduser -S appuser -G appgroup \
 && apk add --no-cache wget

WORKDIR /app

COPY --from=builder /app/build ./build
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./

RUN chown -R appuser:appgroup /app
USER appuser

ENV NODE_ENV=production
EXPOSE 3040

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD wget --no-verbose --tries=1 --spider http://localhost:3040/health || exit 1

CMD ["node", "build/index.js", "--mode", "http", "--port", "3040"]
