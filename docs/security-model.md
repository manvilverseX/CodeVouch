# Security Model

## Core Boundaries

1. **No host execution of arbitrary web inputs:**
   - **Local Docker Compose (`docker-compose.yml`):** Generated COBOL and Java execute in **separate** isolated sandbox containers (`sandbox-cobol`, `sandbox-java`) on an internal `sandbox-net` network with no internet access, no Docker socket, non-root users, 512 MB memory cap, and 128 process limit.
   - **Public single-container deployment (`deploy/Dockerfile` + `deploy/start.sh`, e.g. Cloud Run):** The API, COBOL sandbox, and Java sandbox share **one container** (not separate network-isolated containers). Isolation relies on three OS users (`app`, `cobolbox`, `javabox`) via `setpriv --no-new-privs`, stripped sandbox environments (`env -i`), `deploy/java.policy` (own folder only, no network, no subprocesses), and 60s compile / 15s run timeouts.
2. **Custom CLI execution (`--mode sandbox`, with `--mode local` aliased to `sandbox`):** Host execution of custom COBOL/Java source is disabled. `codevouch/execution/docker_runner.py` compiles and executes each side inside separate ephemeral hardened Docker containers (`--rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 512m --memory-swap 512m --pids-limit 128 --cpus 1 --user 999:999 --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m --tmpfs /work:rw,exec,nosuid,nodev,size=128m -v <payload>:/in:ro`), strips host API keys, enforces strict per-case and container timeouts with forced `docker rm -f` cleanup, and fails safely (`DOCKER_UNAVAILABLE` / `SANDBOX_IMAGE_MISSING`) when Docker or sandbox images are absent. On POSIX hosts, `payload/` is nested inside a `0o700` outer temp dir and `chmod` is skipped on Windows so `FILE_ATTRIBUTE_READONLY` cannot break temp-dir cleanup.
3. **Declarative config validation:** `codevouch.yaml` rejects executable keys (`command`, `cmd`, `shell`, `exec`, `script`, `run`), oversized configs/sources/fixtures, null bytes, and **both relative and absolute** paths resolving outside the config directory (`PATH_TRAVERSAL_REJECTED`).
4. **Report escaping:** HTML reports escape every dynamic string via `html.escape` and embed zero external scripts or CDNs.
5. **Credential handling:** `.env`, `*.pem`, and `*.key` files are gitignored and scanned by `eval/ci_checks.py`. Cloud provider adapters require explicit `allow_data_sharing=True`.
6. **Public demonstration site:** `https://codevouch.vercel.app` sets `REQUIRE_USER_KEY=true` so visitors supply their own Gemini key per request; keys are never logged or saved. Saved runs are **public and shared** across all visitors.

See [`../SECURITY.md`](../SECURITY.md) for vulnerability reporting and known dependency advisories (including Next.js 14).
