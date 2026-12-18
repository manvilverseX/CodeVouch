# Known Limitations

1. **Finite test suites:** Passing evaluated cases reflects behavioural agreement on those cases only; it does not establish equivalence across all possible inputs.
2. **COBOL dialect coverage:** Custom local verification supports a simple batch stdin/stdout subset compiled by GnuCOBOL. CICS, IMS, DB2/EXEC SQL, VSAM random access, JCL, and vendor-specific extensions are unsupported.
3. **Not yet published on PyPI:** Install `codevouch` locally from source (`pip install -e .`).
4. **Live `INTCALC` variance:** In `reports/runs/final_remediation/`, 4 of 5 `B2 INTCALC` runs matched 3/3 held-out cases while `fin-intcalc-B2-4` escalated (`0/3`).
5. **Future statement-date sign discrepancy:** Live run `b2e780ee` (2026-12-13) printed a minus sign when `last_stmt_date > as_of_date`, whereas unsigned COBOL `PIC 9(...)` drops the sign. Reproduced offline in [`examples/interest-calculation/`](../examples/interest-calculation/README.md).
6. **Historical `%` filler quirk:** `legacy-v1` ignores `%` after numeric rates in `INTEREST.RPT` for benchmark continuity. Use default `strict-v2` to flag `%` differences explicitly.
7. **Unverified live AI adapters:** `openai` and `anthropic` adapters are contract-tested with mocks only. Vertex AI (`eval/vertex_smoke.py`) has not been executed live.
8. **Pending human annotations (C6) & timed manual check:** Independent two-person rule labels and a recorded timed manual verification session remain pending ([`HUMAN_TASKS.md`](HUMAN_TASKS.md)).
9. **Low Java mutation scores:** Recorded Java PIT kill rates (`43.06%` on `INTCALC`, `58.93%` on `VALENGN` in `final_remediation`; `43.33%` and `67.48%` on green `fixtures_v2` subsets) show surviving mutants that additional test cases could catch.
10. **Line mapping precision:** Paragraph-level `// @cobol` links validate paragraph names against COBOL source; reading-aid name matching is heuristic and labeled separately.
11. **Public demo & no login:** `https://codevouch.vercel.app` is shared without authentication; never submit proprietary code.
12. **Next.js 14 advisories:** Frontend remains on Next.js 14.2.x; major upgrade is planned separately.
