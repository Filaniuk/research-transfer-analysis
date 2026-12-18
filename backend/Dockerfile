FROM ghcr.io/astral-sh/uv:0.13-python3.12-trixie-slim

WORKDIR /app
ENV UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev

EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "report_generator.main:app", "--host", "0.0.0.0", "--port", "8000"]
