# Gateway AI demo D1: one process serving API and web UI (ticket D1-01).
# Non-root, no telemetry, dependencies pinned by lockfiles. Base images pinned by tag;
# digest pinning follows with the pilot hardening (OPS-01).

FROM node:22.21-bookworm-slim AS web
WORKDIR /build/apps/web
ENV NPM_CONFIG_UPDATE_NOTIFIER=false NPM_CONFIG_FUND=false NPM_CONFIG_AUDIT=false
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --ignore-scripts
COPY apps/web/ ./
COPY packages/contracts/generated/ /build/packages/contracts/generated/
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_NO_CACHE=1 UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1 \
    DO_NOT_TRACK=1 HF_HUB_DISABLE_TELEMETRY=1
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv
RUN groupadd --system --gid 10001 gateway \
    && useradd --system --uid 10001 --gid gateway --home-dir /app --shell /usr/sbin/nologin gateway
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY apps/gateway/ apps/gateway/
COPY packages/privacy/ packages/privacy/
COPY packages/inference/ packages/inference/
COPY tools/fake_provider/ tools/fake_provider/
RUN uv sync --locked --no-dev --python /usr/local/bin/python3.12 \
    && mkdir -p /app/var && chown gateway:gateway /app/var
COPY --from=web /build/apps/web/dist /app/web
# 0.0.0.0 inside the container only. The gateway refuses this bind unless the operator sets
# GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true and publishes the port as 127.0.0.1:8080:8080 (compose.yaml).
ENV GATEWAY_WEB_DIST=/app/web GATEWAY_DATABASE_PATH=/app/var/gateway-demo.sqlite3 \
    GATEWAY_BIND_HOST=0.0.0.0 PATH=/app/.venv/bin:$PATH
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD ["python", "-c", "import os,sys,urllib.request; port = os.environ.get('GATEWAY_PORT') or '8080'; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:' + port + '/health/live', timeout=2).status == 200 else 1)"]
CMD ["gateway-demo"]
