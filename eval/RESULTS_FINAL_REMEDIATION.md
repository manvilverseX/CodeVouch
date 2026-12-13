# CodeVouch Benchmark Results
Scored runs recorded: 30 of 30 (N=5 runs x 3 arms x 2 modules, eval/PROTOCOL.md section 5).

## Baseline Runs

| Arm Module | Runs | Passed | Held-Out Matched (med/min/max of total) | Prompt Tokens (med/min/max) | Completion Tokens (med/min/max) | Cost USD (med/min/max) | Wall Time ms (med/min/max) | Retry Count (med/min/max) | Rollbacks (med/min/max) |
|---|---:|---:|---|---|---|---|---|---|---|
| B0 INTCALC | 5 | 0 | 0/0/0 of 3 | 12203/12203/12203 | 8024/8024/8024 | 0.023721/0.023721/0.023721 | 22694/22223/23226 | 0/0/0 | 0/0/0 |
| B0 VALENGN | 5 | 5 | 1/1/1 of 2 | 7535/7535/7535 | 3857/3857/3857 | 0.011903/0.011903/0.011903 | 20532/18195/29874 | 0/0/0 | 0/0/0 |
| B1 INTCALC | 5 | 5 | 2/2/2 of 3 | 54973/54927/55214 | 23182/23157/23365 | 0.074439/0.074371/0.074976 | 76988/70177/87549 | 2/2/2 | 0/0/0 |
| B1 VALENGN | 5 | 5 | 1/1/1 of 2 | 7535/7535/7535 | 3857/3857/3857 | 0.011903/0.011903/0.011903 | 26503/21998/29704 | 0/0/0 | 0/0/0 |
| B2 INTCALC | 5 | 5 | 3/0/3 of 3 | 78281/78211/146862 | 22172/21058/37865 | 0.078893/0.076129/0.138721 | 73247/59825/146191 | 1/1/3 | 0/0/0 |
| B2 VALENGN | 5 | 5 | 2/2/2 of 2 | 33090/33090/33090 | 8096/7567/8096 | 0.030168/0.028845/0.030168 | 37133/34518/39699 | 0/0/0 | 0/0/0 |

## Failures

| Run ID | Arm | Module | Status | Detail |
|---|---|---|---|---|
| fin-intcalc-B0-1 | B0 | INTCALC | compile_failed | /tmp/cv_java_is2y80oj/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:169: error: not a statement |
| fin-intcalc-B0-2 | B0 | INTCALC | compile_failed | /tmp/cv_java_ra3qoc78/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:169: error: not a statement |
| fin-intcalc-B0-3 | B0 | INTCALC | compile_failed | /tmp/cv_java_4hoi2h18/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:169: error: not a statement |
| fin-intcalc-B0-4 | B0 | INTCALC | compile_failed | /tmp/cv_java_dfbtpb79/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:169: error: not a statement |
| fin-intcalc-B0-5 | B0 | INTCALC | compile_failed | /tmp/cv_java_aviyfumv/src/com/codevouch/gen/intcalc/IntcalcTranslation.java:169: error: not a statement |
| fin-intcalc-B2-4 | B2 | INTCALC | repair_escalated |  |

## Mutation Results

| Run ID | Module | COBOL Killed/Tested/Invalid | COBOL Kill Rate | Java Killed/Tested | Java Kill Rate |
|---|---|---|---|---|---|
| fin-mutation-intcalc | INTCALC | 18/18/0 | 1.0000 | 93/216 | 0.4306 |
| fin-mutation-valengn | VALENGN | 10/10/0 | 1.0000 | 66/112 | 0.5893 |
