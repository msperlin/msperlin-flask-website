# Use the official lightweight Python image.
# https://hub.docker.com/_/python
FROM python:3.13-slim

# Install uv (fast Python package manager) from the official image.
# https://docs.astral.sh/uv/guides/integration/docker/
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Allow statements and log messages to immediately appear in the Knative logs
ENV PYTHONUNBUFFERED=1
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

# Do not keep uv's download cache inside the final image (~140 MB).
ENV UV_NO_CACHE=1

# Create a dedicated unprivileged user and group for running the web service.
RUN groupadd --system app && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app

ENV APP_HOME=/app
WORKDIR $APP_HOME

# Install production dependencies from the lockfile first for Docker layer caching.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev && chown -R app:app "$APP_HOME"

# Copy application code with ownership set to the non-root user.
COPY --chown=app:app . ./

# Put the project virtual environment on PATH so gunicorn is available.
ENV PATH="$APP_HOME/.venv/bin:$PATH"

USER app

# Run the web service on container startup. Here we use the gunicorn
# webserver, with one worker process and 8 threads.
# For environments with multiple CPU cores, increase the number of workers
# to be equal to the cores available.
# Timeout is set to 0 to disable the timeouts of the workers to allow Cloud Run to handle instance scaling.
CMD ["sh", "-c", "exec gunicorn --bind :${PORT:-8080} --workers 1 --threads 8 --timeout 0 app:app"]
