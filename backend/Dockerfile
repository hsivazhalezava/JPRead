# Build from the repo root: the app reads config.yaml and prompts/ next to backend/.
FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH=/app/backend/.venv/bin:$PATH

WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY config.yaml /app/config.yaml
COPY prompts /app/prompts
COPY backend/digest digest
RUN uv sync --locked --no-dev --no-cache

EXPOSE 8000
CMD ["digest", "serve", "--host", "0.0.0.0"]
