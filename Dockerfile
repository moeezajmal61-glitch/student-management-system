# ---------- base: dependencies + application code ----------
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# ---------- test: runs the test suite; the build fails if any test fails ----------
FROM base AS test
RUN pip install -r requirements-dev.txt && python -m pytest -q

# ---------- runtime: the image that is actually deployed ----------
FROM base AS runtime
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1
# --preload creates the app (and the database tables) once, before the workers fork
CMD ["gunicorn", "--preload", "--workers", "2", "--bind", "0.0.0.0:5000", "wsgi:app"]
