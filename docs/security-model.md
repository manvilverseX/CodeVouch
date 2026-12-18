# Security Model

## Core Boundaries

1. **No host execution of arbitrary web inputs:** Public and web-UI runs compile/execute generated COBOL and Java inside isolated Docker sandbox containers (`sandbox-cobol`, `sandbox-java`) on an internal `sandbox-net` network with no internet access, no Docker socket, non-root users, 512 MB memory cap, and 128 process limit.
2. **Local CLI runner safety (`--mode local`):** Uses explicit `argv` lists (`shell=False`), stripped minimal environment variables (never forwarding `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`), isolated temporary directories cleaned on exit, and strict compile/run timeouts.
3. **Declarative config validation:** `codevouch.yaml` rejects executable keys (`command`, `cmd`, `shell`, `exec`, `script`, `run`), oversized files, and relative path traversal outside the config directory.
4. **Report escaping:** HTML reports escape every dynamic string via `html.escape` and embed zero external scripts or CDNs.
5. **Credential handling:** `.env`, `*.pem`, and `*.key` files are gitignored and scanned by `eval/ci_checks.py`. Cloud provider adapters require explicit `allow_data_sharing=True`.
6. **Public demonstration site:** `https://codevouch.vercel.app` sets `REQUIRE_USER_KEY=true` so visitors supply their own Gemini key per request; keys are never logged or saved. Saved runs are **public and shared** across all visitors.

See [`../SECURITY.md`](../SECURITY.md) for vulnerability reporting and known dependency advisories (including Next.js 14).
