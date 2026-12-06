# syntax=docker/dockerfile:1
# DRE-MCP container: CPU-only, non-root, dependencies installed from uv.lock.
ARG PYTHON_IMAGE=python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

FROM ${PYTHON_IMAGE} AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv==0.13.13
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY config ./config
RUN uv sync --frozen --no-dev --no-editable

FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="dre-mcp" \
      org.opencontainers.image.description="Deterministic research engine exposed over MCP/REST/CLI"
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin dre
COPY --from=build --chown=dre:dre /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:${PATH}" PYTHONUNBUFFERED=1 XDG_CACHE_HOME=/home/dre/.cache
USER dre
WORKDIR /home/dre
# stdio by default (e.g. `docker run -i --rm dre-mcp`). For HTTP see compose.yaml:
# non-loopback binding requires DRE_AUTH_TOKEN (enforced at startup).
ENTRYPOINT ["dre-mcp"]
CMD ["--transport", "stdio"]
