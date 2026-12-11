# ---- Base image: small official Python image -------------------------------
FROM python:3.12-slim

# Don't write .pyc files and don't buffer stdout (logs appear immediately)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code
COPY app/ ./app/

# Run as a non-root user, and give it a folder for the log file
RUN useradd --create-home appuser \
    && mkdir -p /var/log/todo-api \
    && chown appuser /var/log/todo-api
USER appuser

EXPOSE 8000

# Docker marks the container "unhealthy" if /health stops answering
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Gunicorn = production WSGI server. One worker keeps Prometheus counters
# in a single process; threads handle concurrent requests.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "app.main:app"]
