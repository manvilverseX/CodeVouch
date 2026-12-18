# CodeVouch

**Live site:** https://codevouch.vercel.app

Saved runs open without a key. A new live run needs your own Gemini API key.
The first load can take about 10 seconds while the server wakes up.

CodeVouch helps an engineer decide whether an AI translation of a COBOL program can be trusted. It runs
the original COBOL and the generated Java on the same inputs, shows every difference with its COBOL line,
and records each human decision in a tamper-evident log.

Built by Team Eternals (Manvil, Suhas, Swarna, Bhuvan) for **CODERED '26, Track 1, PS-01: Verified AI
Modernization of Legacy Code**.

## The problem

A model can rewrite COBOL in seconds, and the result usually compiles. Compiling does not show that it
behaves the same: rounding, day-count rules, packed decimals and fixed-width text break without an error.
In the sample `INTCALC.cbl`, a comment says the program uses banker's rounding. The code does not. On an
interest of exactly $0.005 the real program returns $0.01, where banker's rounding gives $0.00.

## How it works

1. **Understand.** Gemini extracts business rules from the executable COBOL. Each rule cites 1-based
   source lines. Comments are treated as claims to check.
2. **Validate.** Gemini predicts what the program will output from those rules. The unmodified COBOL then
   runs in a sandbox, and its real output replaces any wrong prediction.
3. **Translate and compare.** Gemini writes Java (`BigDecimal`, pinned clock). Both programs run on the
   same inputs and a field-level comparison reports the differences. A bounded repair loop makes at most 3
   attempts and reverts to the last passing snapshot if an attempt makes things worse.
4. **Review.** An engineer accepts, edits or rejects the change. An edit discards the old evidence and
   runs the comparison again. Accepting a change without valid evidence needs a written reason.

The inputs are split in two. The repair loop sees only the *repair* inputs. The *held-out* inputs run once,
after repair has ended, so they show how the Java does on cases it was not tuned for.

Every step is added to a SHA-256 hash chain: `sha256(prev_hash + canonical_json(event))`.

**Supported programs:** `VALENGN` (validation subprogram, 447 lines) and `INTCALC` (batch interest
calculator, 614 lines), with their copybooks.

## Run it

You need Docker Desktop with Compose, about 6 GB of disk, and free ports 3000 and 8000. A
[Gemini API key](https://aistudio.google.com/apikey) is needed only to start *new* live runs.

```bash
cp .env.example .env        # then set GEMINI_API_KEY in .env
docker compose up --build -d --wait
```

The first build takes several minutes. The command returns when all five services are healthy. Database
migrations run by themselves.

| Open | What it is |
| :--- | :--- |
| http://localhost:3000 | The application |
| http://localhost:8000/api/health | State of the API, database, both sandboxes and the Gemini setting |
| http://localhost:8000/docs | API reference |

The API has no login and can start paid model calls, so by default it answers only on your own machine.

## Use it

A new database has no runs. To build one:

1. **Intake:** choose a program.
2. **Run:** select **New live run**. It takes one to three minutes and costs a few cents at list price.
3. **Trace:** read the COBOL beside the Java. Rule and difference links open the cited COBOL line.
4. **Review:** accept, edit or reject the change.
5. **Baseline:** see the recorded benchmark, and below it the runs saved in your own database.
6. **Ledger:** verify the hash chain in the browser and against the backend.

[`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md) has the demo script, health checks and fixes for common problems.

## Test it

| Check | Command |
| :--- | :--- |
| Backend and evaluation tests (Python 3.12) | `pip install -r backend/requirements.txt`, then `python -m pytest -q` |
| Wording, pinned samples and secrets | `python eval/ci_checks.py` |
| API schema matches `docs/openapi.json` | `python -m backend.core.export_openapi --check` |
| Frontend types and build (Node 20) | `cd frontend`, then `npm ci`, `npm run typecheck`, `npm run build` |
| Recorded benchmark, recomputed offline | `python -m eval.run_benchmark --replay --runs-dir reports/runs/final_remediation` |
| Mutation tests in the running sandboxes | `docker compose exec backend python -m eval.mutation --module INTCALC --run-id local --runs-dir /tmp/mutation` |

The automated tests use fake model replies. No test calls Gemini. CI runs the first five on every push.

## Read the evidence

Four numbers look alike and mean different things:

| Number | Meaning | Where |
| :--- | :--- | :--- |
| Rule predictions | How often Gemini *predicted* the COBOL output correctly in Stage 2 | Run screen, `stage2` in the run files |
| Repair parity | Final Java against COBOL on the inputs the repair loop could see | Trace screen |
| **Held-out parity** | Final Java against COBOL on inputs the loop never saw. This is the headline result | Trace and Baseline screens |
| Mutation kill rate | How many deliberately planted bugs the test inputs detect | `reports/runs/final_remediation/fin-mutation-*.jsonl` |

- `reports/runs/` holds one JSON line per benchmark run, including the failures.
- `reports/artifacts/` holds the rules, model replies, prompts, traces, Java and comparison results of a run. The committed
  ones belong to the earlier `remediation` suite: the Java files of the final suite were not kept. Your own live
  runs are written there too and are not committed.
- The Baseline screen labels recorded benchmark results and live database runs separately and never
  combines them.

## Benchmark

Three ways of translating, 5 runs each, same model, settings and inputs: **B0** is one prompt, **B1** adds
retries on compiler errors, **B2** is CodeVouch. Costs are list-price equivalents.

Reproducible offline via `python -m eval.run_benchmark --replay --runs-dir reports/runs/final_remediation`:

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tokens (med) | Completion Tokens (med) | List-Price Cost USD (med) | Wall Time ms (med) | Retries (med) | Rollbacks (med) |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `B0 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 12,203 | 8,024 | $0.023721 | 22,694 | 0 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `2/2/2 of 3` | 54,973 | 23,182 | $0.074439 | 76,988 | 2 | 0 |
| `B2 INTCALC` | 5 | 5 / 5 | `3/0/3 of 3` | 78,281 | 22,172 | $0.078893 | 73,247 | 1 | 0 |
| `B0 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 20,532 | 0 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 26,503 | 0 | 0 |
| `B2 VALENGN` | 5 | 5 / 5 | `2/2/2 of 2` | 33,090 | 8,096 | $0.030168 | 37,133 | 0 | 0 |

- **Final Suite Totals (`30` runs):** `1,103,954` prompt tokens, `373,734` completion tokens, **$1.265524** list-price-equivalent USD.
- **Dual-Module Mutation Testing (`reports/runs/final_remediation/`):**
  - `fin-mutation-intcalc` (`INTCALC`): `18/18` COBOL mutants killed (`1.0000`, `0` invalid); **`93/216` Java PIT mutants killed (`0.4306`)**.
  - `fin-mutation-valengn` (`VALENGN`): `10/10` COBOL mutants killed (`1.0000`, `0` invalid); **`66/112` Java PIT mutants killed (`0.5893`, `0` execution errors)**.
- **Honest Final Suite Notes:**
  - `B2 VALENGN` resolved `VALENGN-0008` and achieved `0` repair retries, `7/7` repair parity, and `2/2` held-out parity across all `5/5` runs.
  - `B2 INTCALC` resolved `INTCALC-0006` and achieved `7/7` repair + `3/3` held-out parity on `4/5` runs (`fin-intcalc-B2-1..3,5` in `1–3` retries), while `fin-intcalc-B2-4` exhausted `3` retries (`repair_escalated`, `0/3` held-out).
  - `B0 INTCALC` failed initial compilation (`5/5`, line `169`), while `B1 INTCALC` recovered compilation in `2` retries (`2/2/2 of 3` held-out).

Five runs on two programs with 3 and 2 held-out inputs is a small sample. It describes these runs and does
not predict other programs. [Earlier suites](docs/BENCHMARK_HISTORY.md) are kept in full.

## Public site

[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) explains how to put CodeVouch online. The page runs on Vercel and the
API runs from one image, [`deploy/Dockerfile`](deploy/Dockerfile). The server has no Gemini key: each visitor adds
their own. It is sent with a live run, and is never saved or logged.

## Limits

- **INTCALC varies between runs.** 4 of 5 recorded B2 runs matched all 3 held-out inputs. One used its 3
  repairs, was escalated and matched none, although the model ran at temperature 0 with a fixed seed.
- **The only live INTCALC run on this version did not pass.** Run `b2e780ee` (2026-12-13) matched 5 of 6 held-out
  and 12 of 13 repair inputs, used all 3 repairs and was escalated. When a statement date is after the run date,
  the Java prints a minus sign that COBOL drops. Gemini predicted 5 of 13 COBOL outputs correctly. This run also
  used generated inputs, so do not compare it directly with the benchmark.
- **A busy Gemini service can stop a run.** In that run, 3 of 7 calls succeeded only on the last allowed try.
- **Default model updated to `gemini-3.5-flash-lite`.** Since 2026-12-01, requests for `gemini-2.5-flash` are
  [answered by `gemini-3.5-flash-lite`](https://ai.google.dev/gemini-api/docs/deprecations), so `gemini-3.5-flash-lite`
  is now the default for Stage 1, Stage 3 and repair. New runs record both the requested and served model.
  The recorded `final_remediation` benchmark (`eval/RESULTS_FINAL_REMEDIATION.md`, `$1.265524`) was recorded earlier
  and stays unchanged.
- **Updated prompts have not been measured live.** Adding `// @cobol PARAGRAPH-NAME` method markers and the general
  edited-PIC sign suppression rule has not yet been measured in a live benchmark run (`fixtures_v2/` also awaits a live run).
- **The report comparison ignores one character.** COBOL leaves out the `%` after the interest rate. A `%` in the
  Java report is not counted as a difference.
- **Rule accuracy is pending human labels.** It needs two named people to label the rules independently. One set of labels
  exists for VALENGN and none by a named person for INTCALC, so no precision or recall is reported (`docs/HUMAN_TASKS.md`).
- **Vertex AI has not been tested live.** `eval/vertex_smoke.py` checks settings dry-run and supports `--confirm-paid`,
  but no live Google Cloud run has been executed yet.
- **No manual verification time has been recorded.** `eval/manual_check.py` records timed `n=1` human verification; a
  human run is still pending.
- **Per-unit review with checked paragraph links.** Stage 3 splits Java methods marked with `// @cobol PARAGRAPH-NAME`
  into separate `ChangeUnit` items linked to verified 1-based COBOL paragraph ranges (`Shared helper code` groups adjacent
  unmarked helpers). Editing one unit re-runs the whole program and marks accepted neighbours `rechecked`.
- **Two trace modes stay distinct.** Checked translator paragraph links are shown separately from the page's name-matching reading aid.
- **The B0/B1/B2 choice on a live run is only a label.** Every live run uses the full pipeline.
- **Java mutation scores are low** (43% and 59%), so the inputs would miss some bugs in the Java.
- **There is no login.** Do not expose the local setup. The public image needs no login to be safe for your key,
  but every visitor can see and review every run on that site.
- **Next.js 14 has open security advisories** that are fixed only in a later major version. The affected image
  endpoint is turned off. The local setup binds to localhost by default. A Next.js upgrade is planned.

[`docs/COMPLIANCE.md`](docs/COMPLIANCE.md) compares the code with every requirement in the plan.

## Architecture

| Service | Role | Port | Network |
| :--- | :--- | :---: | :--- |
| `frontend` | Next.js 14, React 18, Three.js, Monaco (served locally) | 3000 | `app-net` |
| `backend` | FastAPI, `google-genai`, SQLAlchemy, Alembic | 8000 | `app-net`, `sandbox-net` |
| `db` | PostgreSQL 16: saved runs and the audit chain | not published | `app-net` |
| `sandbox-cobol` | GnuCOBOL runner | not published | `sandbox-net` |
| `sandbox-java` | OpenJDK 17, JUnit, JaCoCo, PIT | not published | `sandbox-net` |

Generated code runs only in the sandboxes: read-only file system, non-root user, 512 MB, 128 processes, no
internet (`sandbox-net` is internal) and no Docker socket.

```text
backend/core/       API, shared contracts, Gemini client, sandbox client
backend/stages/     Stage 1 to 3 and the repair loop
backend/sandboxes/  COBOL and Java runners, comparison, traces, input split
backend/audit/      Hash chain, fault injection, database migrations
eval/               Protocol, benchmark, mutation tests, ground truth, CI checks
fixtures/           Test inputs and the frozen repair/held-out split
frontend/           The web application
reports/            Recorded runs, artifacts and team phase reports
samples/            Unmodified COBOL programs (read-only, checked by SHA-256)
```

## Settings

`.env.example` explains every setting. The ones you are most likely to change:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | empty | Needed for live runs |
| `GEMINI_MODEL_STAGE1`, `_STAGE3`, `_REPAIR` | `gemini-3.5-flash-lite` | Model for each stage |
| `GEMINI_TIMEOUT_S` | `180` | Limit for one model call |
| `APP_ENV` | `dev` | `demo` turns off the developer page `/dev-ui` |
| `BIND_ADDRESS` | `127.0.0.1` | `0.0.0.0` exposes the app to your network |
| `GEMINI_PROVIDER` | `gemini_api` | `vertex_ai` also needs `VERTEX_PROJECT_ID` and Google credentials inside the backend container. Not tested live |

## Pinned Sample Repositories & Licenses

| Rank | Repository | URL | License | Pinned Upstream Commit / Role |
| :--- | :--- | :--- | :--- | :--- |
| #1 | `brookejlacey/cobol-banking-masterclass` | https://github.com/brookejlacey/cobol-banking-masterclass | MIT License | `bb4b386454bfca0335889f2047b0c6c7bbde6abb` — Primary COBOL benchmark corpus flattened under `samples/cobol-banking-masterclass/` (`VALENGN.cbl`, `INTCALC.cbl`, copybooks); read-only and SHA-256 verified in CI |
| #2 | `devrimgunduz/pagila` | https://github.com/devrimgunduz/pagila | PostgreSQL License | Conditional stretch database schema corpus (`pagila_sandbox`, never migrated by app `C7`) |
| #3 | `spring-projects/spring-petclinic` | https://github.com/spring-projects/spring-petclinic | Apache License 2.0 | Supplementary open-source Java reference corpus |
| #4 | `aws-samples/aws-mainframe-modernization-carddemo` | https://github.com/aws-samples/aws-mainframe-modernization-carddemo | Apache License 2.0 | Reference enterprise mainframe benchmark (`CBACT04C` batch interest/VSAM/JCL) scoped in `reports/Enterprise_Pilot_Plan.md` |

## More documents

- [Project master plan](docs/CodeVouch_Project_Master_Plan.md) and [compliance status](docs/COMPLIANCE.md)
- [Demo runbook](docs/DEMO_RUNBOOK.md)
- [Evaluation protocol](eval/PROTOCOL.md) and [earlier benchmark suites](docs/BENCHMARK_HISTORY.md)
- [Enterprise pilot plan](reports/Enterprise_Pilot_Plan.md)

Released under the [MIT License](LICENSE). The samples keep their own [licenses](samples/LICENSES.md).
