# CodeVouch Demo Runbook & 3-Minute Backup Shot List

On-screen label for recorded video: **Recorded backup**

1. **0:00–0:35 — Overview (`/`):** Show `VALENGN.cbl` (447 lines) and `INTCALC.cbl` (614 lines), sandbox readiness, and open a completed `VALENGN` run. Say: *"CodeVouch verifies AI-assisted COBOL-to-Java translation against unmodified COBOL in isolated Docker sandboxes."*
2. **0:35–1:15 — Run & 3-Stage Pipeline (`#run`):** Show Stage 1 (rules anchored to 1-based COBOL lines), Stage 2 (COBOL oracle + `-ftraceall` coverage), and Stage 3 (Java `BigDecimal` + `Clock`).
3. **1:15–2:00 — Source Traceability (`#trace`):** Click a COBOL line reference (`VALENGN.cbl:188-192`) to highlight the exact COBOL lines beside the Java file.
4. **2:00–2:35 — Human Review & Audit Ledger (`#review`, `#ledger`):** Show per-unit Accept/Edit/Reject controls and the SHA-256 hash chain (`verified: true`).
5. **2:35–3:00 — Benchmark Analytics (`#baseline`):** Show the 30-run `B0`/`B1`/`B2` comparison (`eval/RESULTS_FINAL_REMEDIATION.md`, `$1.265524`, `18/18` INTCALC COBOL mutants killed, `10/10` VALENGN COBOL mutants killed).
