# CodeVouch Enterprise Pilot Plan

Target: one batch program, `CBACT04C` (interest calculator), from AWS CardDemo
([aws-samples/aws-mainframe-modernization-carddemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo),
Apache-2.0, read at commit `59cc6c2`). CodeVouch has **not** been run on this program.
Facts about the program below come from reading its source; effort figures are estimates.

## 1. Goal and exit test

Show a customer, on code CodeVouch was not built around, what the evidence chain produces:
a Java translation, the observed record-level parity on N inputs (M held-out), every
mismatch mapped to a field, and a human accept or reject on each change.

The pilot succeeds if the team can run it from a fresh clone, a reviewer can trace each
mismatch to a COBOL line, and every failure is reported. A parity figure is a result of
the pilot, not a promise made before it.

## 2. What the program does

| Item | From the source |
|---|---|
| Size | 652 lines, five `COPY` books (`CVTRA01Y`, `CVACT03Y`, `CVTRA02Y`, `CVACT01Y`, `CVTRA05Y`) |
| Input | `TCATBALF` (indexed, read in order), `XREFFILE` (indexed with an alternate key), `DISCGRP` (indexed) |
| Updated | `ACCTFILE` (indexed, records rewritten) |
| Output | `TRANSACT` (sequential, 350-byte records) |
| Parameter | `PARM='2022071800'` from `INTCALC.jcl`, received through `LINKAGE` |
| Formula | `(TRAN-CAT-BAL * DIS-INT-RATE) / 1200`, no `ROUNDED`, so the result is cut to 2 decimals |
| Rate lookup | By account group; if missing, retries with group `DEFAULT` |
| Fees | `1400-COMPUTE-FEES` is empty |

## 3. Findings to raise with the customer before translating

1. **The last account's balance looks like it is never updated.** The update for the final
   account sits in an `ELSE` branch of the main loop that cannot be reached once
   end-of-file ends the loop. Its interest transactions are written, but its
   `ACCTFILE` record is not rewritten. This is from reading the code; confirm it by
   running it. The translation must reproduce the behaviour or the customer must
   approve the change in writing.
2. **The shipped sample data computes no interest.** All 50 `TCATBALF` records in
   `app/data/ASCII/tcatbal.txt` have a zero balance. Parity measured on it would say
   nothing about the formula. The pilot needs generated boundary data (negative
   balances, fractions of a cent, missing rate group, one account, many categories).
3. **Output contains the current date and time.** Transaction timestamps come from
   `FUNCTION CURRENT-DATE`. Pin the full timestamp for both sides, not only the date.

## 4. Effort: VSAM, EBCDIC and JCL

| Work | What it involves | Estimate (person-days) |
|---|---|---:|
| VSAM | Load the four indexed files with GnuCOBOL loader programs, including the `XREFFILE` alternate key; unload `ACCTFILE` after the run for comparison | 3 |
| EBCDIC | Start from the repository's ASCII copies, which keep zoned-decimal sign characters such as `{`; set the matching GnuCOBOL sign option and test negative values. Converting the EBCDIC files is only needed for the customer's own data, and packed fields must be converted field by field from the copybook, never as plain text | 1 (ASCII), 3 more for real EBCDIC data |
| JCL | Replace the job step with a driver that passes the `PARM` and maps each `DD` name to a file; add a stub for the abend routine `CEE3ABD` | 2 |
| Comparison | Add `ACCTFILE` and `TRANSACT` as record-level output channels (today the channel list covers only `VALENGN` and `INTCALC`) | 3 |
| Fixtures | Generated boundary cases with a frozen repair / held-out split | 3 |
| Scored runs and review | `N=5` runs per arm (`B0`, `B1`, `B2`), human review, report | 3 |

About 15 working days for one engineer, 18 with real EBCDIC data. Assumes the
interest program only; other CardDemo programs, CICS screens and DB2 are out of scope.

## 5. CI / pull-request bot

- Runs on pull requests that change a translated Java file.
- Compiles and runs COBOL and Java in the existing sandboxes (no network, read-only),
  then posts one comment: observed parity on N inputs (M held-out), mismatched fields
  with their COBOL lines, and the commit checked.
- Needs no model API key, because it re-runs stored translations. Model calls stay in a
  separate, manually started job, so pull requests from forks never see the key.
- Reports only. It does not approve or merge; the review gate stays with a person.

## 6. Data residency in India (checked 2026-12-10)

Source: [Google Cloud data residency page](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency).

- The code can already call Vertex AI in Mumbai: `GEMINI_PROVIDER=vertex_ai`,
  `VERTEX_PROJECT_ID`, `VERTEX_LOCATION=asia-south1`. This path has not been tested
  against a live project.
- The page lists India processing for Gemini 2.5 Flash in its **128k** context row, not
  in the 1M row.
- The page also states that regional online processing outside the US and EU requires
  Single Zone Provisioned Throughput. **Do not tell a customer that switching the
  region is enough** until Google confirms which purchase option their project needs.
- The `global` endpoint may process requests in any Google Cloud location. Use the
  `asia-south1` endpoint.
- COBOL source and copybooks are sent to the model. The audit log and run files stay on
  the machine that runs CodeVouch. Customer account data should not leave their network:
  generate test data instead.

## 7. What the pilot needs from the customer

Permission to send source code to the chosen model endpoint, a person who can decide
whether the legacy behaviour in section 3 is intended, and sample data layouts (not
real records).
