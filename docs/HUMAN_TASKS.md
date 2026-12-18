# Human Tasks for CodeVouch

Only a person can complete the five tasks below. Each task takes a few minutes.

## 1. Rule Accuracy Labelling (Gap 1)
- **Who:** Two named people working independently. (`VALENGN` has labels from Suhas only; `INTCALC` currently lists `CodeVouch-Audit`, which is not a person, so `INTCALC` needs two named people.)
- **Time needed:** 25–40 minutes per module.
- **How to run:**
  1. Prepare blind packets (labellers must not see Gemini's rules or each other's files first):
     ```powershell
     .\.venv\Scripts\python.exe -m eval.adjudicate_stage1 --prepare-packet INTCALC
     ```
  2. Person 1 and Person 2 each fill in their own JSON copy based on `eval/ground_truth/packets/INTCALC_annotator2_packet.md`.
  3. Generate a suggested pairs file (never auto-agreed; overwrites are refused):
     ```powershell
     .\.venv\Scripts\python.exe -m eval.adjudicate_stage1 --reconcile --gt1 <person1.json> --gt2 <person2.json> --out eval/ground_truth/intcalc_pairs.json
     ```
  4. Review `intcalc_pairs.json` together, set `agreed: true` or `false` for every suggested pair and every unmatched rule, then write a new agreed file:
     ```powershell
     .\.venv\Scripts\python.exe -m eval.adjudicate_stage1 --reconcile --gt1 <person1.json> --gt2 <person2.json> --pairs eval/ground_truth/intcalc_pairs.json --out eval/ground_truth/intcalc_rules_agreed.json
     ```
  5. Score precision and recall against an agreed extraction & adjudication file:
     ```powershell
     .\.venv\Scripts\python.exe -m eval.adjudicate_stage1 --gt eval/ground_truth/intcalc_rules_agreed.json --extracted <extracted.json> --adjudications <adjudications.json>
     ```
- **How to tell it is done:** `agreed: true` is saved with two human names in `intcalc_rules_agreed.json`, and the scoring command prints precision and recall without error.

## 2. Timed Manual Verification (Gap 2)
- **Who:** One person familiar with reading basic COBOL arithmetic (`docker compose up -d --wait` must be running; `sandbox-cobol` runs inside Docker's internal `sandbox-net` and is reached via `backend`).
- **Time needed:** 10–15 minutes.
- **How to run:**
  ```powershell
  docker compose run --rm -T -i backend python -m eval.manual_check --module INTCALC --case INTCALC-0001
  ```
  (Because `./reports/manual_checks` is mounted into `backend` at `/app/reports/manual_checks`, the saved `n=1` file appears on your computer and in the Baseline view.)
- **How to tell it is done:** A new `n=1` file is written under `reports/manual_checks/` with your name, exact duration, and `matched_expected`.

## 3. Human-Accepted Benchmark Parity (Gap 3)
- **Who:** One person reviewing benchmark translations.
- **Time needed:** 10–20 minutes after a live benchmark run writes its Java artifacts under `<runs-dir>/artifacts/`.
- **How to run:**
  1. List runs waiting for review:
     ```powershell
     .\.venv\Scripts\python.exe -m eval.acceptance list --runs-dir reports/runs/v2_suite
     ```
  2. Record a decision per unit (`accepted` or `rejected` with a typed reason for rejections or non-full-parity acceptances):
     ```powershell
     .\.venv\Scripts\python.exe -m eval.acceptance record --runs-dir reports/runs/v2_suite --run-id <run_id> --reviewer "<Your Name>" --decisions <decisions.json>
     ```
  3. Verify hashes and render the benchmark report with human-accepted parity:
     ```powershell
     .\.venv\Scripts\python.exe -m eval.acceptance verify --runs-dir reports/runs/v2_suite
     .\.venv\Scripts\python.exe -m eval.run_benchmark --replay --runs-dir reports/runs/v2_suite --human-acceptance
     ```
- **How to tell it is done:** Every record verifies cleanly and `Human-Accepted Parity` shows held-out parity over accepted runs instead of `Not recorded`.

## 4. Live Vertex AI Smoke Test (Gap 7)
- **Who:** Project owner with Google Cloud access.
- **Time needed:** 5 minutes.
- **Before running:** Put `VERTEX_PROJECT_ID` and `VERTEX_LOCATION=asia-south1` in `.env`, and sign in with `gcloud auth application-default login` (or run inside `backend` with mounted ADC).
- **How to run:**
  1. Safe check (no API call):
     ```powershell
     .\.venv\Scripts\python.exe -m eval.vertex_smoke
     ```
  2. Live paid call (1 small request, under `$0.001`):
     ```powershell
     .\.venv\Scripts\python.exe -m eval.vertex_smoke --confirm-paid
     ```
     Inside Docker:
     ```powershell
     docker compose exec backend python -m eval.vertex_smoke --confirm-paid
     ```
- **How to tell it is done:** It prints `region=asia-south1` and the served model without errors.

## 5. Recorded Backup Video (Gap 4)
- **Who:** Presenter.
- **Time needed:** 5 minutes to record a 3-minute screen capture.
- **How to run:** Follow `docs/DEMO_RUNBOOK.md` ("Three-minute backup video") with **"Recorded backup"** visible on screen.
- **How to tell it is done:** A playable 3-minute video file is saved locally (outside git).
