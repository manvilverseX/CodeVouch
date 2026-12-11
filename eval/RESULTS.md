# CodeVouch Benchmark Results
Scored runs recorded: 30 of 30 (N=5 runs x 3 arms x 2 modules, eval/PROTOCOL.md section 5).

## Baseline Runs

| Arm Module | Runs | Passed | Held-Out Matched (med/min/max of total) | Prompt Tokens (med/min/max) | Completion Tokens (med/min/max) | Cost USD (med/min/max) | Wall Time ms (med/min/max) | Retry Count (med/min/max) | Rollbacks (med/min/max) |
|---|---:|---:|---|---|---|---|---|---|---|
| B0 INTCALC | 5 | 5 | 0/0/0 of 3 | 11187/11187/11187 | 5447/5447/5447 | 0.016974/0.016974/0.016974 | 22123/21221/24372 | 0/0/0 | 0/0/0 |
| B0 VALENGN | 5 | 0 | 0/0/0 of 2 | 6518/6518/6518 | 3372/3372/3372 | 0.010385/0.010385/0.010385 | 15014/14588/15831 | 0/0/0 | 0/0/0 |
| B1 INTCALC | 5 | 5 | 0/0/0 of 3 | 11187/11187/11187 | 5447/5447/5447 | 0.016974/0.016974/0.016974 | 22547/21441/25447 | 0/0/0 | 0/0/0 |
| B1 VALENGN | 5 | 5 | 0/0/0 of 2 | 26988/26978/26993 | 10359/10297/10359 | 0.033994/0.033836/0.033995 | 51399/42299/52384 | 2/2/2 | 0/0/0 |
| B2 INTCALC | 5 | 0 | 0/0/0 of 3 | 90642/90642/90642 | 24122/24122/24122 | 0.087498/0.087498/0.087498 | 61415/56755/62773 | 3/3/3 | 0/0/0 |
| B2 VALENGN | 5 | 5 | 0/0/0 of 2 | 62902/56141/62902 | 17571/14131/17605 | 0.062798/0.053248/0.062883 | 97547/93241/112068 | 3/3/3 | 0/0/0 |

## Failures

| Run ID | Arm | Module | Status | Detail |
|---|---|---|---|---|
| intcalc-live-B2-1 | B2 | INTCALC | compile_failed | Missing java.time.Clock pinning |
| intcalc-live-B2-2 | B2 | INTCALC | compile_failed | Missing java.time.Clock pinning |
| intcalc-live-B2-3 | B2 | INTCALC | compile_failed | Missing java.time.Clock pinning |
| intcalc-live-B2-4 | B2 | INTCALC | compile_failed | Missing java.time.Clock pinning |
| intcalc-live-B2-5 | B2 | INTCALC | compile_failed | Missing java.time.Clock pinning |
| valengn-live-B0-1 | B0 | VALENGN | compile_failed | /tmp/cv_java_1b60q85_/src/com/codevouch/gen/valengn/ValengnTranslation.java:25: error: ';' expected |
| valengn-live-B0-2 | B0 | VALENGN | compile_failed | /tmp/cv_java_p69v4bjx/src/com/codevouch/gen/valengn/ValengnTranslation.java:25: error: ';' expected |
| valengn-live-B0-3 | B0 | VALENGN | compile_failed | /tmp/cv_java_kmy0sil_/src/com/codevouch/gen/valengn/ValengnTranslation.java:25: error: ';' expected |
| valengn-live-B0-4 | B0 | VALENGN | compile_failed | /tmp/cv_java_y6tc34ld/src/com/codevouch/gen/valengn/ValengnTranslation.java:25: error: ';' expected |
| valengn-live-B0-5 | B0 | VALENGN | compile_failed | /tmp/cv_java_txbir8h7/src/com/codevouch/gen/valengn/ValengnTranslation.java:25: error: ';' expected |
| valengn-live-B2-1 | B2 | VALENGN | repair_escalated |  |
| valengn-live-B2-2 | B2 | VALENGN | repair_escalated |  |
| valengn-live-B2-3 | B2 | VALENGN | repair_escalated |  |
| valengn-live-B2-4 | B2 | VALENGN | repair_escalated |  |
| valengn-live-B2-5 | B2 | VALENGN | repair_escalated |  |

## Mutation Results

| Run ID | Module | COBOL Killed/Tested/Invalid | COBOL Kill Rate | Java Killed/Tested | Java Kill Rate |
|---|---|---|---|---|---|
| mutation-intcalc-001 | INTCALC | 18/18/0 | 1.0000 | - | - |
