#!/bin/sh
# Starts both sandbox runners and the API, each as its own user. Must start as root to switch users.
set -eu

# A sandbox starts with an empty environment, so it sees none of the host's settings, and restarts if it dies.
sandbox() {
  user=$1
  shift
  while true; do
    setpriv --reuid="$user" --regid="$user" --init-groups --no-new-privs \
      env -i PATH="$PATH" HOME="/home/$user" PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 "$@" || true
    sleep 1
  done
}

sandbox cobolbox uvicorn backend.sandboxes.gnucobol.runner:app --host 127.0.0.1 --port 9001 --log-level warning &
sandbox javabox SANDBOX_JAVA_POLICY=/app/deploy/java.policy \
  uvicorn backend.sandboxes.java_jacoco.runner:app --host 127.0.0.1 --port 9002 --log-level warning &

export HOME=/home/app
exec setpriv --reuid=app --regid=app --init-groups --no-new-privs sh -c '
  umask 077
  alembic -c backend/audit/alembic.ini upgrade head
  python -m backend.core.sample_runs load deploy/sample_runs.json
  exec uvicorn backend.core.app:app --host 0.0.0.0 --port "$PORT"
'
