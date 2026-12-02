# Multi-stage build: the first stage installs the app, the second stage runs it.
ARG PYTHON_IMAGE=python:3.14-slim-trixie

# Build stage: install the app and its dependencies into a virtual environment.
FROM ${PYTHON_IMAGE} AS builder
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml .
COPY gist_api gist_api
RUN pip install --no-cache-dir . && pip uninstall -y pip

# Runtime stage: copy only the virtual environment and run as a non-root user.
FROM ${PYTHON_IMAGE}
ARG APP_VERSION=1.0.0
LABEL org.opencontainers.image.title="gist-api" \
      org.opencontainers.image.description="HTTP API that returns a GitHub user's public gists" \
      org.opencontainers.image.version="${APP_VERSION}"

# gunicorn reads PORT and WEB_CONCURRENCY; override them with -e at run time.
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080 \
    WEB_CONCURRENCY=2

# Apply Debian security updates, remove pip (not needed at run time) and add a non-root user.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && /usr/local/bin/python -m pip uninstall -y pip \
    && useradd --uid 10001 --user-group --create-home appuser

# Run from the user's home folder, which this user can write to.
WORKDIR /home/appuser
COPY --from=builder /opt/venv /opt/venv

USER appuser
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT}/health', timeout=2)"

CMD ["gunicorn", "--access-logfile", "-", "gist_api.app:create_app()"]
