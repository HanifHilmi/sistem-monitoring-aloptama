# SIMOLA backend image: API, worker and CLI share this image (PRD DOC-01/03).
FROM python:3.13.13-slim-bookworm AS deps
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
RUN pip install --no-cache-dir uv==0.12.2
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

FROM deps AS build
COPY simola ./simola
RUN uv sync --frozen --no-dev

# The drawing service of the pictures (FR-PIC-001): the same code with a browser, in an image of its own, so that no
# other container carries one. Built with `target: pictures`. The browser comes before SIMOLA's code, so that a change of
# the code doesn't download it again.
FROM deps AS pictures-deps
RUN uv sync --frozen --no-dev --group pictures --no-install-project

FROM python:3.13.13-slim-bookworm AS pictures
ENV PATH="/app/.venv/bin:${PATH}" \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin simola \
    && mkdir -p /data/pictures && chown simola:simola /data/pictures
WORKDIR /app
COPY --from=pictures-deps /app/.venv ./.venv
# libatomic1: the browser's installer needs it and the slim image doesn't have it
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
COPY simola ./simola
USER simola
CMD ["python", "-m", "simola.pictures.draw"]

FROM python:3.13.13-slim-bookworm AS runtime
# Pango and HarfBuzz for WeasyPrint, which draws the monthly PDF report (R3.5); its fonts ship with the code.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin simola \
    && mkdir -p /data/fetch /data/net /data/pictures && chown simola:simola /data/fetch /data/net /data/pictures
# /data/fetch: the copies of a fetched system's files (WIDB). /data/net: the results of the network checks.
# /data/pictures: the socket file of the drawing service. All are mounted as named volumes, which take these folders,
# owner included, the first time; a host folder Docker creates belongs to root, and the worker and netcheck run as
# simola.
WORKDIR /app
COPY --from=build --chown=simola:simola /app /app
ENV PATH="/app/.venv/bin:${PATH}" \
    XDG_CACHE_HOME=/tmp/.cache \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER simola
EXPOSE 8000
CMD ["uvicorn", "--factory", "simola.api.app:create_app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
