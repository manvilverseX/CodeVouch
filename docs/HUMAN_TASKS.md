# Human Tasks for CodeVouch

Each task below requires a human reviewer or operator.

## 1. Rule Accuracy Labelling (Gap 1)
- **Who:** Two named human labellers (INTCALC currently lists `CodeVouch-Audit`, which is not a person; VALENGN has Suhas only).
- **Time needed:** ~20–30 minutes per module.
- **Commands:**
  1. Open the blind packet in `eval/ground_truth/packets/INTCALC_annotator2_packet.md` (do not look at Gemini's rules first).
  2. Fill in `eval/ground_truth/packets/INTCALC_annotator2_blank.json` (and `VALENGN_annotator2_blank.json` for VALENGN).
  3. Reconcile and score:
     ```powershell
     .\.venv\Scripts\python.exe -m eval.adjudicate_stage1 --module INTCALC --reconcile
     ```
- **Done when:** `agreed: true` appears with two named human labellers and precision/recall are printed.

## 2. Timed Manual Verification (Gap 2)
- **Who:** One human reviewer.
- **Time needed:** ~5–10 minutes.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe -m eval.manual_check --module INTCALC --case INTCALC-0001
  ```
- **Done when:** `reports/manual_checks/INTCALC_INTCALC-0001_n1.json` is written with your name, duration, and `matched_expected`.

## 3. Live Vertex AI Smoke Test (Gap 7)
- **Who:** Project owner with GCP access.
- **Time needed:** ~2 minutes.
- **Commands:**
  1. Dry-run check: `.\.venv\Scripts\python.exe -m eval.vertex_smoke`
  2. Live paid call (after setting `VERTEX_PROJECT_ID` in `.env`): `.\.venv\Scripts\python.exe -m eval.vertex_smoke --confirm-paid`
- **Done when:** Region (`asia-south1`) and served model are printed without errors.

## 4. Recorded Backup Video (Gap 4)
- **Who:** Presenter.
- **Time needed:** ~5 minutes.
- **Instructions:** Follow `docs/DEMO_RUNBOOK.md` and keep the on-screen label **"Recorded backup"** visible.
