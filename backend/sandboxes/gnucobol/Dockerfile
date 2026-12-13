FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH="/opt/venv/bin:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        gnucobol \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv

RUN groupadd --system sandbox \
    && useradd --system --gid sandbox --create-home --home-dir /home/sandbox sandbox

RUN pip install --no-cache-dir \
    "fastapi==0.165.2" \
    "uvicorn[standard]==0.56.0" \
    "pydantic==2.14.4"

WORKDIR /app

COPY --chown=sandbox:sandbox backend/core/contracts.py /app/backend/core/contracts.py
COPY --chown=sandbox:sandbox backend/sandboxes/clock_pinning.py /app/backend/sandboxes/clock_pinning.py
COPY --chown=sandbox:sandbox backend/sandboxes/gnucobol/runner.py /app/backend/sandboxes/gnucobol/runner.py

RUN chown -R sandbox:sandbox /app /opt/venv

EXPOSE 9001

USER sandbox

CMD ["uvicorn", "backend.sandboxes.gnucobol.runner:app", "--host", "0.0.0.0", "--port", "9001"]
