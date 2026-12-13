FROM python:3.15-trixie@sha256:4150102bd245c4ac13cad52d3ab4f6e9ecfc725283a6b3775fcb00a6934fdeeb AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0

WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

FROM python:3.15-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d

COPY --from=builder --chown=app:app /app /app
WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app"

VOLUME /data

ENTRYPOINT [ "python3", "/app/main.py" ]
