# CodeVouch API for a public host: the backend and both sandboxes in one container.
# docker-compose.yml stays the way to run it locally. Build from the repository root:
#   docker build -f deploy/Dockerfile -t codevouch-public .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN apt-get update \
    && apt-get install -y --no-install-recommends gnucobol openjdk-17-jdk-headless \
    && rm -rf /var/lib/apt/lists/*

# Three users, so code in a sandbox cannot read the database or the memory of the process that holds keys.
RUN useradd --system --create-home app \
    && useradd --system --create-home cobolbox \
    && useradd --system --create-home javabox \
    && install -d -o app -g app -m 700 /data \
    && install -d -o cobolbox -g cobolbox -m 700 /work

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY fixtures fixtures
COPY eval eval
COPY samples samples
COPY deploy deploy

# REQUIRE_USER_KEY: every visitor brings a Gemini key; a key set on the server is ignored.
ENV REQUIRE_USER_KEY=true \
    APP_ENV=demo \
    APP_DATABASE_URL=sqlite:////data/codevouch.db \
    CODEVOUCH_ARTIFACTS_DIR=/data/artifacts \
    SANDBOX_COBOL_URL=http://127.0.0.1:9001 \
    SANDBOX_JAVA_URL=http://127.0.0.1:9002 \
    CORS_ORIGINS=https://codevouch.vercel.app \
    PORT=8000

EXPOSE 8000
CMD ["sh", "deploy/start.sh"]
