FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY fixtures /app/fixtures
COPY eval /app/eval

ENV PYTHONPATH=/app

EXPOSE 8000

# Migrations are idempotent, so a fresh database and an existing one both start with one command.
CMD ["sh", "-c", "alembic -c backend/audit/alembic.ini upgrade head && exec uvicorn backend.core.app:app --host 0.0.0.0 --port 8000"]
