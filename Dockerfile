# Multi-stage, non-root, distroless-style runtime (hardened baseline).
# Builder stage installs deps; runtime contains only app + deps.
FROM python:3.12-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements-optional.txt ./
RUN pip install --no-cache-dir --upgrade 'pip==24.3.1' && \
    pip install --no-cache-dir --prefix=/install -r requirements-optional.txt

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/usr/local/lib/python3.12/site-packages:/app
WORKDIR /app
# copy installed deps and app
COPY --from=builder /install /usr/local
COPY . .
# non-root user
RUN useradd -m -u 10001 appuser && chown -R appuser:appuser /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/state', timeout=3)"]
CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
