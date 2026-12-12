# CodeVouch Benchmark Results
Scored runs recorded: 30 of 30 (N=5 runs x 3 arms x 2 modules, eval/PROTOCOL.md section 5).

## Baseline Runs

| Arm Module | Runs | Passed | Held-Out Matched (med/min/max of total) | Prompt Tokens (med/min/max) | Completion Tokens (med/min/max) | Cost USD (med/min/max) | Wall Time ms (med/min/max) | Retry Count (med/min/max) | Rollbacks (med/min/max) |
|---|---:|---:|---|---|---|---|---|---|---|
| B0 INTCALC | 5 | 0 | 0/0/0 of 3 | 12045/12045/12045 | 8576/8486/8576 | 0.025054/0.024828/0.025054 | 20499/20054/20933 | 0/0/0 | 0/0/0 |
| B0 VALENGN | 5 | 5 | 1/1/1 of 2 | 7377/7377/7377 | 4833/4787/4833 | 0.014296/0.014181/0.014296 | 14889/14637/16540 | 0/0/0 | 0/0/0 |
| B1 INTCALC | 5 | 5 | 0/0/0 of 3 | 32704/32703/32877 | 17002/16991/17044 | 0.052316/0.052288/0.052454 | 41742/40867/47472 | 1/1/1 | 0/0/0 |
| B1 VALENGN | 5 | 5 | 1/1/1 of 2 | 7377/7377/7377 | 4833/4833/4833 | 0.014296/0.014296/0.014296 | 14836/14671/14940 | 0/0/0 | 0/0/0 |
| B2 INTCALC | 5 | 5 | 3/3/3 of 3 | 145581/145581/145581 | 41578/41578/41578 | 0.147620/0.147620/0.147620 | 117927/116310/122902 | 3/3/3 | 1/1/1 |
| B2 VALENGN | 5 | 5 | 2/2/2 of 2 | 93815/93784/93826 | 23666/23597/23689 | 0.087309/0.087138/0.087362 | 53947/52413/55095 | 3/3/3 | 0/0/0 |

## Failures

| Run ID | Arm | Module | Status | Detail |
|---|---|---|---|---|
| rem-intcalc-B0-1 | B0 | INTCALC | compile_failed | /tmp/cv_java_8g02aalu/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:189: error: incompatible types: List<Object> |
| rem-intcalc-B0-2 | B0 | INTCALC | compile_failed | /tmp/cv_java_qxbno843/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:210: error: incompatible types: List<Object> |
| rem-intcalc-B0-3 | B0 | INTCALC | compile_failed | /tmp/cv_java_g4wbfesq/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:210: error: incompatible types: List<Object> |
| rem-intcalc-B0-4 | B0 | INTCALC | compile_failed | /tmp/cv_java_96k302e_/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:210: error: incompatible types: List<Object> |
| rem-intcalc-B0-5 | B0 | INTCALC | compile_failed | /tmp/cv_java_vmllcxiv/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:189: error: incompatible types: List<Object> |
| rem-intcalc-B2-1 | B2 | INTCALC | repair_escalated |  |
| rem-intcalc-B2-2 | B2 | INTCALC | repair_escalated |  |
| rem-intcalc-B2-3 | B2 | INTCALC | repair_escalated |  |
| rem-intcalc-B2-4 | B2 | INTCALC | repair_escalated |  |
| rem-intcalc-B2-5 | B2 | INTCALC | repair_escalated |  |
| rem-valengn-B2-1 | B2 | VALENGN | repair_escalated |  |
| rem-valengn-B2-2 | B2 | VALENGN | repair_escalated |  |
| rem-valengn-B2-3 | B2 | VALENGN | repair_escalated |  |
| rem-valengn-B2-4 | B2 | VALENGN | repair_escalated |  |
| rem-valengn-B2-5 | B2 | VALENGN | repair_escalated |  |

## Mutation Results

| Run ID | Module | COBOL Killed/Tested/Invalid | COBOL Kill Rate | Java Killed/Tested | Java Kill Rate |
|---|---|---|---|---|---|
| rem-mutation-intcalc | INTCALC | 18/18/0 | 1.0000 | 105/240 | 0.4375 |
| rem-mutation-valengn | VALENGN | 10/10/0 | 1.0000 | - | - |
