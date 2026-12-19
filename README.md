# CodeVouch

**Behavioural verification framework for AI-generated legacy software modernisation (COBOL → Java).**

**Live demo:** https://codevouch.vercel.app *(saved runs open without a key; a new live run needs your own Gemini API key; first load can take about 10 seconds while the server wakes up)*

When an AI model translates COBOL to Java, the result often compiles cleanly while silently changing rounding, sign handling, decimal scale, or fixed-width padding. CodeVouch compares observable behaviour on identical inputs, reports structured field-level discrepancies, supports local and Docker-isolated execution, and keeps a tamper-evident human-review ledger.

- **Status:** Alpha (`0.2.0`) · **License:** [MIT](LICENSE) · **Python:** `>=3.11` · **Modes:** Offline (zero cost), Local Runner, Docker Sandbox, Optional AI
- **No paid API keys required** to install, run examples, replay historical benchmarks, or execute the test suite.

---

## Why Compilation Is Not Enough

In the pinned MIT sample [`INTCALC.cbl`](samples/cobol-banking-masterclass/INTCALC.cbl), a comment claims the program uses banker's rounding. The executable `COMPUTE ... ROUNDED` statement actually rounds **half away from zero** (`HALF_UP`). On exact interest of `$0.005`, the real COBOL returns `$0.01`, while banker's rounding returns `$0.00` — both compile without errors.

Try it offline right now (Mode A — no Docker, Java, COBOL, or API key required):

```powershell
# Clone and install the lightweight core package locally (source install; not yet published to PyPI)
git clone https://github.com/manvilverseX/CodeVouch.git
cd CodeVouch
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .

# 1. Check environment readiness
codevouch doctor

# 2. Run a matching example (exit code 0 -> PASS)
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch.yaml

# 3. Detect the deliberate banker's rounding bug (exit code 1 -> FAIL, VALUE_MISMATCH)
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml

# 4. Generate a standalone HTML report (XSS-escaped, no external assets)
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml --format html --output report.html
```

*(On macOS/Linux, activate the virtual environment with `source .venv/bin/activate`.)*

---

## Three Operating Modes

| Mode | What It Does | Requires | API Cost |
| :--- | :--- | :--- | :--- |
| **Mode A — Offline** | Deterministic output comparison (`strict-v2`, `decimal-normalized`, `legacy-v1`), 5 runnable examples, report generation, historical benchmark replay | Python 3.11+ (`pydantic`, `pyyaml`) | **$0** |
| **Mode B — Execution** | Compiles and executes COBOL/Java pairs inside ephemeral hardened Docker sandboxes (`--mode sandbox`; `--mode local` aliases `sandbox`) — never on the host | Docker + sandbox images (`docker compose build sandbox-cobol sandbox-java`) | **$0** |
| **Mode C — AI-Assisted** | Optional Stage 1 rule extraction, Stage 3 translation, and bounded 3-attempt repair (`gemini` default; optional `openai`/`anthropic` adapters) | Explicit API key + `allow_data_sharing=True` | Paid by user |

---

## What Currently Works vs Known Limitations

**Working today:**
- Reusable `codevouch` Python package & CLI (`doctor`, `capabilities`, `validate-config`, `compare`, `verify`, `benchmark --replay`, `report`) with stable exit codes (`0`–`5`).
- Exact `Decimal` comparison policies (`strict-v2` default flags `%` differences, `decimal-normalized`, `legacy-v1` historical compatibility).
- Declarative `codevouch.yaml` workflow rejecting executable shell keys and path traversal.
- Safe JSON, plain-text, Markdown, and `html.escape`-protected HTML reports.
- Five original MIT-licensed examples under [`examples/`](examples/README.md), including rounding (`HALF_UP` vs `HALF_EVEN`) and future statement-date sign regression.
- Full-stack web app (`frontend/` + `backend/` + PostgreSQL + GnuCOBOL/Java Docker sandboxes) with SHA-256 hash-chain audit ledger and multi-unit human review (`accept`, `edit`, `reject`).
- Offline replay of 30 recorded benchmark runs (`reports/runs/final_remediation/`).

**Known limitations (read honestly):**
- **Finite test cases only:** Agreement on evaluated inputs never establishes mathematical equivalence for all inputs.
- **Alpha PyPI status:** `codevouch` is **not** published on PyPI yet; install from local source or Git.
- **COBOL dialect subset:** Simple batch stdin/stdout + copybook layouts (`VALENGN`/`INTCALC` via Docker sandbox). CICS, IMS, DB2/EXEC SQL, VSAM random I/O, and JCL are not supported (`codevouch capabilities`).
- **OpenAI & Anthropic adapters:** Implemented behind optional extras with mock contract tests; **not yet tested live** against paid cloud APIs. Vertex AI is likewise untested live.
- **Live `INTCALC` variance & statement-date bug:** In recorded runs, 4 of 5 `B2 INTCALC` runs matched 3/3 held-out cases while 1 escalated (`0/3`). A live run on 2026-12-13 (`b2e780ee`) matched 5/6 held-out cases and leaked a minus sign when the statement date exceeded the run date (reproduced offline in [`examples/interest-calculation/`](examples/interest-calculation/README.md)).
- **Human ground truth (C6) & timed manual check:** Independent two-annotator rule labels and a recorded human verification timer are still pending ([`docs/HUMAN_TASKS.md`](docs/HUMAN_TASKS.md)), so no rule precision/recall is claimed.
- **Public demo & Next.js 14:** Live demo (`https://codevouch.vercel.app`) is shared and uses visitor-supplied Gemini keys (`REQUIRE_USER_KEY=true`). Never upload proprietary code. Frontend pins Next.js 14 (upgrade tracked in [`ROADMAP.md`](ROADMAP.md)).

See [`docs/limitations.md`](docs/limitations.md) for the full list.

---

## Python API & CLI Quick Look

```python
from codevouch import verify, render_report

result = verify(
    original="examples/rounding-half-up-vs-bankers/original.cbl",
    translated="examples/rounding-half-up-vs-bankers/Buggy.java",
    expected_outputs="examples/rounding-half-up-vs-bankers/expected.json",
    actual_outputs="examples/rounding-half-up-vs-bankers/actual_buggy.json",
    policy="strict-v2",
)
print(result.summary.label)        # FAIL: 1/3 evaluated test cases agreed (33.33%)
print(result.exit_code)            # ExitCode.MISMATCH (1)
html = render_report(result, "html")
```

See [`docs/python-api.md`](docs/python-api.md) and [`docs/cli-reference.md`](docs/cli-reference.md).

---

## Full Web Stack (Docker Compose)

```powershell
cp .env.example .env    # set GEMINI_API_KEY only if starting new live AI runs
docker compose up --build -d --wait
```

| Service | URL / Port | Purpose |
| :--- | :--- | :--- |
| `frontend` | `http://localhost:3000` | Next.js 14 Chain-of-Custody UI (Monaco served locally) |
| `backend` | `http://localhost:8000/api/health` | FastAPI API, Stage 1–3 orchestrator, SHA-256 ledger |
| `db` | internal (`app-net`) | PostgreSQL 16 |
| `sandbox-cobol` | internal (`sandbox-net`) | GnuCOBOL runner (no internet, no Docker socket) |
| `sandbox-java` | internal (`sandbox-net`) | OpenJDK 17, JUnit, JaCoCo, PIT |

Live web runs accept `B2` only (`B0`/`B1` return HTTP `422` so labels never misrepresent execution).

---

## Recorded Historical Benchmark (`final_remediation`)

Reproducible offline via `codevouch benchmark --replay --runs-dir reports/runs/final_remediation` (30 runs, `N=5 × 3 arms × 2 modules`, historical `legacy-v1` C3 comparison, list-price-equivalent USD):

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tok (med) | Completion Tok (med) | Cost USD (med) | Wall ms (med) | Retries (med) |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| `B0 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 12,203 | 8,024 | $0.023721 | 22,694 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `2/2/2 of 3` | 54,973 | 23,182 | $0.074439 | 76,988 | 2 |
| `B2 INTCALC` | 5 | 5 / 5 | `3/0/3 of 3` | 78,281 | 22,172 | $0.078893 | 73,247 | 1 |
| `B0 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 20,532 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 26,503 | 0 |
| `B2 VALENGN` | 5 | 5 / 5 | `2/2/2 of 2` | 33,090 | 8,096 | $0.030168 | 37,133 | 0 |

- **Totals:** `1,103,954` prompt tokens, `373,734` completion tokens, **$1.265524** list-price-equivalent USD.
- **Mutation testing:** `INTCALC` COBOL `18/18` (`1.0000`), Java PIT `93/216` (`0.4306`); `VALENGN` COBOL `10/10` (`1.0000`), Java PIT `66/112` (`0.5893`).
- Historical suites remain immutable under `reports/runs/` and [`docs/BENCHMARK_HISTORY.md`](docs/BENCHMARK_HISTORY.md).

---

## Documentation

| Guide | Topic |
| :--- | :--- |
| [Getting Started](docs/getting-started.md) | Mode A / B / C quick start on Windows & Linux |
| [Architecture](docs/architecture.md) | Package, backend, sandbox, and ledger overview (Mermaid) |
| [Comparison Policies](docs/comparison-policies.md) | `strict-v2`, `decimal-normalized`, `legacy-v1` |
| [CLI Reference](docs/cli-reference.md) | Commands, flags, JSON errors, exit codes `0`–`5` |
| [Python API](docs/python-api.md) | `verify()`, `compare_outputs()`, `render_report()` |
| [Custom Programs](docs/custom-programs.md) | `codevouch.yaml` schema & dialect support matrix |
| [AI Providers](docs/providers.md) | Mock, Gemini, OpenAI, Anthropic adapters & privacy guards |
| [Benchmarking](docs/benchmarking.md) | Offline replay vs live execution & historical evidence |
| [Testing](docs/testing.md) | Test categories, CI checks, and coverage |
| [Security Model](docs/security-model.md) | Sandbox isolation, config safety, XSS escaping, demo boundaries |
| [Troubleshooting](docs/troubleshooting.md) | Common Windows, Python, Docker, and compiler issues |
| [Limitations](docs/limitations.md) | Full honest inventory of current gaps |
| [Contributing](CONTRIBUTING.md) | Setup, PR workflow, and useful contributor tasks |
| [Security Policy](SECURITY.md) | Vulnerability reporting & supported versions |
| [Roadmap](ROADMAP.md) | Planned improvements |

---

## Project History, Attribution & License

Originally built by **Team Eternals** (Manvil, Suhas, Swarna, Bhuvan) for **CODERED '26, Track 1, PS-01: Verified AI Modernization of Legacy Code**.

- **CodeVouch License:** [MIT License](LICENSE) (`Copyright (c) 2026 Manvil G. Shetty`)
- **Pinned Sample Repositories & Licenses:** See [`samples/LICENSES.md`](samples/LICENSES.md) (`brookejlacey/cobol-banking-masterclass`, MIT License, SHA-256 verified in CI).
