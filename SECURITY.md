# Security Policy

## Supported Versions

| Version / Branch | Support Status |
| :--- | :--- |
| `0.2.x` (`codevouch` package / current `main`) | Active development & security fixes |
| `0.1.x` (CODE RED '26 hackathon freeze) | Historical reference only |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities, exposed credentials, or sandbox escapes.

- **Preferred channel:** Use GitHub Private Vulnerability Reporting on this repository: `https://github.com/manvilverseX/CodeVouch/security/advisories/new` (if not yet enabled on the repository settings, contact the maintainer privately before disclosing details).
- **Dedicated security email:** Not yet configured (pending maintainer decision).

Include a minimal reproduction, affected file/version, and impact description.

## Security Boundaries & Design

- **Declarative config only:** `codevouch.yaml` rejects executable keys (`command`, `cmd`, `shell`, `exec`, `script`, `run`) and rejects relative path traversal outside the config directory.
- **No arbitrary code execution on the public demo:** Custom program compilation (`--mode local`) runs only on the developer's local machine via explicit `argv` lists with stripped minimal environments (API keys are never forwarded), temporary directories, and strict timeouts. Do **not** expose local endpoints directly to the public internet.
- **Docker sandbox isolation (Compose vs public single-container):** In local `docker-compose.yml`, generated COBOL and Java execute in separate containers on internal `sandbox-net` (no internet, no Docker socket, non-root users, read-only filesystems where supported, 512 MB RAM, 128 PIDs). In the public single-container image (`deploy/Dockerfile` + `deploy/start.sh`), API + both sandboxes share one container separated by three OS users (`app`, `cobolbox`, `javabox`) via `setpriv --no-new-privs`, empty sandbox env (`env -i`), and `deploy/java.policy` (no network, own folder only) rather than separate container network namespaces.
- **Public demo boundaries:** The public site (`https://codevouch.vercel.app`) uses visitor-supplied Gemini keys (`REQUIRE_USER_KEY=true`). Keys are sent over HTTPS per request and are not saved or logged. Saved runs on the public site are shared and visible to all visitors—**never upload confidential or proprietary source code to the public demo**.
- **Report XSS protection:** Standalone HTML reports escape all dynamic strings with `html.escape` and load zero external scripts or stylesheets.
- **AI provider privacy:** Cloud provider adapters (`gemini`, `openai`, `anthropic`) refuse to transmit source code unless `allow_data_sharing=True` is explicitly provided.

## Known Dependency Advisories

- **Frontend Next.js 14:** `frontend/package.json` pins Next.js `14.2.x`, which has upstream advisories addressed only in newer major releases. Image optimization endpoints are not exposed for arbitrary untrusted traffic on the local dev stack, and migrating to Next.js 15+ / React 19 is tracked as a dedicated upgrade task in [ROADMAP.md](ROADMAP.md).
- **Python optional SDKs:** `openai`, `anthropic`, and `google-genai` are optional extras and are not installed unless explicitly requested.
