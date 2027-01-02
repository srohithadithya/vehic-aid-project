FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    postgresql-client \
    redis-tools \
    curl \
    netcat-traditional \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
# Using extra flags to be robust against network/DNS issues
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade --timeout 100 --retries 10 pip setuptools wheel && \
    pip install --no-cache-dir --timeout 100 --retries 10 -r requirements.txt

# Copy entrypoint and make it executable
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# Copy application code
COPY --chown=root:root . .

# Run as an unprivileged user; writable only where the app needs to write.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/logs /app/staticfiles /app/media \
    && chown -R appuser:appuser /app/logs /app/staticfiles /app/media
USER appuser

# Expose port
EXPOSE 8000

# Set entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]

# Default command
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://127.0.0.1:8000/healthz/ || exit 1

CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "vehic_aid_backend.asgi:application"]
