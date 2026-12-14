# Demo runbook

## Before the day

1. Pull the latest code, then rebuild: `docker compose up --build -d --wait`.
2. Open http://localhost:8000/api/health. Expect `"status":"ok"` and `"gemini":"configured"`.
3. Make one live run for each program and review it, so both have saved evidence.
   INTCALC results vary: run it again if it is escalated, and say so in the demo.
4. Record the backup video and label it as a recording. It is not in the repository.
5. Check the projector: the screens are laid out for 1440 px and also work at phone width.

Rebuilding keeps the database. **Do not run `docker compose down -v`: `-v` deletes every saved run.**

## Five-minute path

| Screen | Show | Say |
| :--- | :--- | :--- |
| Intake | INTCALC card | A translation that compiles can still move money |
| Run | Saved run, then the missed predictions | The real COBOL overrules the model's reading |
| Trace | Rounding rule, then its COBOL lines | The comment says banker's rounding. The code does not |
| Review | Edit one line | The old evidence is discarded and the comparison runs again |
| Baseline | B0, B1, B2 | All 30 runs, including the failures |
| Ledger | Simulate tamper, then Verify chain | The tampering happens only in this browser tab |

A live edit re-check takes about 30 seconds for VALENGN. A full live run takes one to three minutes.

## Without internet

Everything except new live runs works offline: saved runs, edits with re-verification, the benchmark and the
ledger. The fonts and the code editor are served by the app. To show the benchmark being recomputed:

```bash
docker compose cp reports/runs/final_remediation backend:/tmp/runs
docker compose exec backend python -m eval.run_benchmark --replay --runs-dir /tmp/runs
```

## When something fails

| You see | Cause | Do |
| :--- | :--- | :--- |
| `Server offline` | Backend is not up | `docker compose ps`, then `docker compose logs backend --tail 50` |
| `Service down` | The database or a sandbox is not reachable. Hover over the label for which one | `docker compose up -d --wait` |
| `GEMINI_API_KEY_MISSING` | No key in `.env` | Set it, then `docker compose up -d backend` |
| `GEMINI_HTTP_429` | Rate limit, after 3 retries | Wait a minute, then **Run it again** |
| `GEMINI_TIMEOUT` | No answer in 180 s. The call may still be billed | Run it again, or raise `GEMINI_TIMEOUT_S` |
| `SANDBOX_UNAVAILABLE` | A sandbox is down. Saved evidence is unchanged | `docker compose up -d --wait`, then repeat |
| `RUN_INTERRUPTED` | The backend restarted during the run | Run it again |
| `FIXTURES_UNAVAILABLE` | An old run was saved without its inputs | Start a new run |
| Port is already allocated | Another program uses 3000 or 8000 | Change `FRONTEND_PORT` or `BACKEND_PORT`. Also update `CORS_ORIGINS` or `NEXT_PUBLIC_API_URL` to match, then rebuild |

## Back up the saved runs

```bash
docker compose exec -T db pg_dump -U codevouch codevouch_app > codevouch-backup.sql
```

## Three-minute backup video ("Recorded backup")

Keep the on-screen label **Recorded backup** visible throughout the recording.

| Time | Screen | Action | What to say |
| :--- | :--- | :--- | :--- |
| 0:00–0:35 | Intake | Show VALENGN and INTCALC cards, then click a saved run | CodeVouch checks AI-generated Java against unmodified COBOL in isolated Docker sandboxes. |
| 0:35–1:15 | Run | Inspect Stage 1 rules, Stage 2 oracle, and Stage 3 translation | The real COBOL overrules predicted behaviour before Java is accepted. |
| 1:15–2:00 | Trace | Click a rule or difference, highlight the linked Java unit, and toggle Full source | Every difference links back to exact 1-based COBOL lines. |
| 2:00–2:35 | Review | Check unit link basis, accept/edit one unit, and verify neighbour invalidation | Editing one change re-runs the whole program and marks other accepted changes `rechecked`. |
| 2:35–3:00 | Baseline & Ledger | Show B0/B1/B2 30-run comparison and click Verify chain | All 30 runs (`$1.265524`) and SHA-256 event hashes stay auditable offline. |

