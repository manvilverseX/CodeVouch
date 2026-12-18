# TASK: close the remaining gaps between CodeVouch and its master plan

You are a senior engineer working in `C:\CodeVouch` on Windows (PowerShell 5.1, no `&&`). CodeVouch translates COBOL
to Java with Gemini, runs both programs on the same inputs, shows every difference, and records human decisions in a
SHA-256 ledger. It is a hackathon entry (Code Red '26, PS-01). Its whole value is honest evidence, so a false or
invented result is worse than an unfinished feature.

The core product works. Eight planned items are missing or incomplete, and three areas are weak. Complete the parts
that code can complete, and prepare everything a human needs for the rest.

| Gap | Your job |
| :-- | :-- |
| 1. Rule accuracy needs two human labellers | Make the workflow easy and correct. Humans label |
| 2. No timed manual verification | Build the timing tool. A human does the check |
| 3. Headline metric must use human-accepted Java | Build the acceptance record and the metric. A human accepts |
| 4. No labelled backup video | Write the shot list. A human records |
| 5. Review works on the whole Java file, not on each change | Build it fully |
| 6. Java parts are not linked to exact COBOL lines | Build it fully, with validation |
| 7. Vertex AI never run live | Build a guarded smoke test. A human runs it |
| 8. Retired Gemini model is requested | Fix it |
| Weak: few unseen inputs, weak Java mutation score, unreliable INTCALC | Improve as described in Phase 5 |

## 1. Read first

Read these before you edit anything:

- `docs/CodeVouch_Project_Master_Plan.md` (the authority; contracts C1 to C16), `docs/COMPLIANCE.md`, `README.md`,
  `eval/PROTOCOL.md`, `docs/DEPLOYMENT.md`, `.github/workflows/ci.yml`
- `backend/core/contracts.py`, `app.py`, `evidence.py`, `gemini_client.py`, `sample_runs.py`
- `backend/stages/stage3_translate.py`, `repair_loop.py`; `backend/sandboxes/semantic_diff.py`, `trace_mapper.py`,
  `fixture_split.py`
- `eval/pipeline_arm.py`, `baselines.py`, `run_benchmark.py`, `adjudicate_stage1.py`, `mutation.py`, `ci_checks.py`
- `frontend/src/components/views/Review.tsx`, `Trace.tsx`, `Run.tsx`, `Baseline.tsx`,
  `frontend/src/hooks/useCase.ts`, `frontend/src/lib/case-data.ts`, `frontend/src/data/feature-status.ts`

The facts in this prompt were checked on 2026-12-14. If the code disagrees with this prompt, trust the code and say so
in your report.

## 2. Hard rules

**Git**
- Run `git fetch origin`, then create `feat/master-plan-gaps` from `origin/main`. Older local branches contain history
  that must not return, so never branch from them, merge them or push them.
- Leave the untracked files alone: `claude-code-prompt.md`, `design-ref/`, `gemini-hydrogen-prompt.md`.
- Stage only named files. Never use `git add -A` or `git add .`.
- Make one local commit per phase. Add no AI co-author line or AI credit.
- Do not push, open a pull request, merge, force-push, reset, stash, rewrite history or delete branches. The user
  pushes.

**Secrets and money**
- Never print, read aloud or commit `.env` or any key. Never add a key to the server, the image or a log.
- Make no paid or live Gemini or Vertex call. Tests use the existing fake clients. If a live run is useful, write the
  exact command and its estimated cost in the report for the user.
- Change nothing in Google Cloud, Vercel or GitHub settings.

**Evidence**
- Never edit or delete anything in `reports/runs/`, `reports/artifacts/`, `eval/RESULTS*.md`, `samples/`,
  `eval/mutants/`, existing files in `fixtures/`, or Docker database volumes. New results go in new folders.
- Do not edit the master plan or `deploy/sample_runs.json`.
- Never invent labels, timings, reviewer names, acceptances, parity figures, rule scores or line mappings. Show
  "Not recorded" where a human result is missing.
- Never fill in a file that a human must fill in, even as an example that could be mistaken for real data.
- Never weaken, skip or delete a test to make it pass. If a requirement changes a test, explain why.
- The words banned by `eval/ci_checks.py` must not appear anywhere. Write "observed parity on N inputs (M held-out)".

**Scope**
- Do not build: login, roles, multi-tenancy, security dashboards, Kafka, Spring Boot, Stage 4 (`pagila`), Stage 5, or a
  redesign. Do not upgrade Next.js or add dependencies.

**Compatibility**
- The web page deploys as soon as `main` is merged, but the public API is redeployed later by hand. The new frontend
  must work with the old API's responses, and the new backend must load old saved runs.
- Every new response field is therefore optional with a safe default. An old run shows as one change unit, exactly as it
  does today, and its ledger still verifies.

## 3. How to work

Work through the phases in order. At the end of each phase, run its checks, fix failures, commit, and write one short
progress note. Continue without waiting for approval. Stop and ask only if you would have to break a hard rule.

First record a baseline, before any edit:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe eval/ci_checks.py
.\.venv\Scripts\python.exe -m backend.core.export_openapi --check
```

The last known result was 198 passed and 2 skipped. Report any difference.

Docker Desktop may be off. If `docker info` fails, continue with the unit tests, and list every sandbox check you could
not run. Do not claim it ran.

## Phase 1: use a supported Gemini model (gap 8)

Google retired `gemini-2.5-flash` on 2026-12-01. It now answers those requests with `gemini-3.5-flash-lite`.

1. Confirm the model status and price on the official Gemini deprecations and pricing pages. If you cannot open them, say
   so and use the values already recorded in `eval/pricing.json`.
2. Make `gemini-3.5-flash-lite` the default for Stage 1, Stage 3 and repair. This names the model that already
   answers, so behaviour and price should not change. Update `gemini_client.py`, `.env.example`, `docker-compose.yml`,
   `eval/pricing.json` defaults and the affected tests. Keep the old price entry, because recorded runs need it.
3. Check whether this model honours `temperature` and `seed`. If Google says they are ignored, keep sending only what the
   API accepts and document the limit. Do not remove the C13 settings without evidence.
4. Keep recording both the requested and the served model. If they differ, show that plainly on the Run screen and in
   benchmark output.
5. Do not edit `.env`. Tell the user which three variable names to update there, and whether the hosted API overrides
   them.

## Phase 2: separate change units with checked COBOL links (gaps 5 and 6, backend)

Today `translate_and_verify_detailed` creates one `ChangeUnit` holding the whole Java class.

**Markers from the translator**
1. Ask the model to put one comment directly above every Java method that implements COBOL logic:
   `// @cobol PARAGRAPH-NAME` (or several names, comma separated). It gives names, never line numbers.
2. Put this instruction in `c16_translation_spec`, because B0, B1 and B2 must receive the same packaging rules. Require the
   repair prompt to keep the markers.

**Checking the links**
3. Write a small module, for example `backend/stages/change_units.py`. Resolve each name to its real paragraph and
   1-based physical start and end lines by parsing the COBOL source. Reuse the paragraph logic in `trace_mapper.py` if it
   fits. The line numbers always come from the source, never from the model.
4. A name that does not exist is discarded and recorded as unresolved. A unit with no valid name has mapping basis
   `unmapped`. A resolved link has basis `translator_named_paragraph`. The interface must say that the link is the
   translator's claim, and that only the paragraph's existence and lines were checked.

**Splitting the Java**
5. Split the final Java into contiguous units at method level. The splitter must handle strings, characters, text blocks,
   comments, annotations, nested braces and nested classes.
6. The split must be lossless: joining the units in order returns the exact original bytes. The first unit includes the
   package, imports and fields. The closing lines belong to the last unit. Adjacent methods with the same paragraphs
   may form one unit.
7. If markers are missing or parsing fails, create exactly one unit, as today. Never fail a run because of splitting.

**Contracts**
8. Add optional fields to `ChangeUnit`, such as `title`, `java_lines` (range in the whole file), `mapping_basis`,
   `cobol_paragraphs`, `unresolved_paragraphs` and `sequence`. `java_code` holds that unit's slice.
   `legacy_lines` and `rule_ids` contain only what belongs to that unit: link a rule when its lines overlap the unit's
   resolved paragraphs. Keep a visible list of rules linked to no unit.
9. Add the whole Java file to the run response as an optional field. For an old run, it is the single unit's code. IDs
   stay `C-<run>-NNN` and are made only by the backend.
10. Parity belongs to the whole program, because one method cannot run alone. Several units will share the same evidence.
    `app.py` (two places), `evidence.py`, `useCase.ts` and `case-data.ts` currently join the parity results of all
    changes. With several units this would multiply every count, so 20 inputs could show as 200. Store or count program
    parity once, and add a regression test for it.
11. Fix every other place that assumes one unit: `stage3.changes[0]` in `eval/pipeline_arm.py`, `changes[0]` in
    `evidence.py`, and `changes.find(...)` in `Trace.tsx`. Search for more. Saved artifacts must contain the whole Java file.

**Review behaviour**
12. Accept and reject apply to one unit. Accepting without valid program evidence still needs a typed reason.
13. Editing a unit replaces only its slice. Rebuild the whole file, then compile and compare the whole program on the same
    saved inputs.
14. The new evidence applies to all units. The edited unit becomes `rechecked`. Other units that were `accepted` or
    `checked` also become `rechecked`, because their old evidence no longer applies and they need a fresh decision. A
    `rejected` unit stays rejected.
15. Recompute units after an edit without losing identity: existing units keep their IDs. If an edit adds methods, they stay
    inside the edited unit.
16. A sandbox outage changes nothing. A failed compile saves the edit with invalid evidence, as today.
17. The program counts as human-accepted only when every unit is accepted. Expose this as a derived value. Do not add an
    "accept all" button.
18. Record in the ledger: the unit, its range, its mapping basis, the whole-file hash before and after, and which
    units lost their decision. Keep `append_event()` as the only writer.

**Linking a difference to Java**
19. When a difference has a `legacy_source` line inside a resolved paragraph, name the linked unit and its Java range. Use a
    new optional range field with its basis. Do not put a guessed line in `candidate_source`. If no unit or several units
    match, leave it empty or list the candidates honestly.

Update `docs/openapi.json` with `python -m backend.core.export_openapi`, then `npm run gen:types` in `frontend/`. Do not
hand-edit generated types. Decide whether any saved shape needs an Alembic migration. If so, keep a single head and old
runs readable.

**Tests to add:** lossless split on both saved Java files in `reports/artifacts/remediation/`; braces inside strings and
comments; missing, unknown and multiple markers; old one-unit run loads and its ledger verifies; parity counted once; edit
rebuilds the correct file; an accepted neighbour loses its decision after an edit; rejected neighbour stays rejected;
outage changes nothing; program accepted only when all units are.

## Phase 3: review and trace screens (gaps 5 and 6, frontend)

Keep the current design, fonts, motion and layout language.

1. **Review:** list the units with title, state, COBOL lines, linked rules and link basis. Selecting one shows its Java
   beside its COBOL lines. Show "X of N changes accepted". Accept, edit and reject act on the selected unit.
2. Before an edit is submitted, say that the whole program will run again and that other accepted changes will need a new
   decision.
3. **Trace:** show the whole Java file. Clicking a unit highlights its Java range and COBOL lines. Clicking a difference
   opens the COBOL line, and the linked Java range when there is one.
4. Label checked links and the older name-matching reading aid differently. Show unmapped units openly.
5. Old runs and old API responses must look and work as they do now.
6. Support keyboard use and a 375 px wide screen. Text must not overflow.

## Phase 4: tools for the human tasks (gaps 1, 2, 3, 4 and 7)

Create `docs/HUMAN_TASKS.md`: one short section per task with who, time needed, exact commands, and how to tell it is done.
Write it for someone who is not a programmer.

**Rule labels.** `eval/adjudicate_stage1.py` already prepares blind packets, reconciles and scores. Test the whole path with
temporary test data, and fix real defects. Facts: VALENGN has labels from Suhas only, and INTCALC's labels are by
"CodeVouch-Audit", which is not a person, so INTCALC needs two new human labellers. The tool must refuse to report precision
or recall until two named people have labelled, reconciled and adjudicated. Labellers must not see Gemini's rules or each
other's labels first. Explain where the extracted rules come from and which command produces the final score.

**Timed manual check.** Build `python -m eval.manual_check --module INTCALC --case <id>`. It shows the input and the source
location, starts a timer, takes the person's hand-worked answer, stops the timer, and only then runs or loads the real
COBOL output and compares. It saves name, start, end, duration, answer and result to a new file marked `n=1`. An abandoned
session is not a result. The interface and README show the time only when a real record exists.

**Human-accepted parity.** The plan's headline metric covers Java that a person accepted, but the benchmark scores it
automatically.
- Make new benchmark runs keep their whole Java, units and comparison evidence in `reports/artifacts/<suite>/<run_id>/`,
  and record the real commit SHA. The 30 runs in `final_remediation` did not keep their Java, so they can never be
  accepted later. Do not pretend otherwise.
- Add a separate, append-only acceptance record tied to the run ID and the Java's SHA-256, with reviewer name, decision per
  unit, reason and time. Refuse a record whose hash does not match. Apply the same acceptance process to B0, B1 and B2.
- Report automatic parity and human-accepted parity in separate columns. With no records, show "Not recorded (0 of N
  reviewed)". Never hide rejected runs: show accepted, rejected and not reviewed counts.
- Replaying `final_remediation` must still reproduce `eval/RESULTS_FINAL_REMEDIATION.md` exactly, because CI compares them.

**Vertex AI.** Build `python -m eval.vertex_smoke`. By default it only checks settings and prints what it would do. A real
call needs `--confirm-paid`. It makes one small call, prints the region and the served model, and never prints credentials.
Check whether the chosen model is offered in `asia-south1`. If not, report it and do not silently change the region.

**Backup video.** Write a 3-minute shot list in `docs/DEMO_RUNBOOK.md`: screen, action, what to say, and the on-screen label
"Recorded backup". Use only features and numbers that exist.

## Phase 5: stronger proof

**More unseen inputs.** The current suite has 3 held-out inputs for INTCALC and 2 for VALENGN. Keep `fixtures/` unchanged and
create `fixtures_v2/`, which the benchmark can select with `--fixtures-dir`.
- Give each module at least 10 held-out and 10 repair inputs with its own frozen `split.json`.
- Derive them from PIC limits and COBOL branches: rounding at half a cent, truncation, zero and negative balances,
  leap years, month ends, each day-count type, statement date after the run date, closed accounts, and several accounts
  per file. For VALENGN, cover each function code, valid and invalid.
- Assign the split by the existing deterministic hash method before seeing any Java result. Expected outputs come only from
  the unmodified COBOL.
- Keep benchmark results from the two suites separate. Never merge or compare them as one.

**Java mutation score.** Recorded kill rates are 43% (INTCALC) and 59% (VALENGN). Use the PIT reports to find which surviving
mutants lack an input that reaches them, and add inputs to the v2 suite. Do not edit mutants, disable mutators or
exclude code to raise the score. If Docker is running, measure on the Java already saved in `reports/artifacts/`, and
write results to a new folder. This uses no Gemini. Report the real score, even if it falls.

**INTCALC reliability.** In run `b2e780ee`, 17 of 19 inputs matched. When the statement date is after the run date, the Java
prints a minus sign that COBOL drops. Find the exact COBOL reason from the PIC clauses. If it is a general COBOL rule, such
as an unsigned field losing its sign, add that rule to the shared `c16_translation_spec` for all arms, in general terms.
Do not put INTCALC answers, field names or held-out inputs in any prompt, and do not loosen the comparison. You cannot
claim that this improves results without a live run, so list it as "not yet measured".

Prompts change in this work, so any new benchmark needs a new suite name. Add the planned command, number of runs and cost
estimate to the report. Do not run it.

## Phase 6: documents and final checks

1. Update `README.md`, `docs/COMPLIANCE.md`, `docs/DEMO_RUNBOOK.md`, `docs/DEPLOYMENT.md` and
   `frontend/src/data/feature-status.ts`. Mark something "implemented" only with evidence. Human tasks stay "pending".
   Use short, plain sentences.
2. State in `docs/DEPLOYMENT.md` that the API must be redeployed by hand, and that this clears runs made on the public site.
3. Run everything CI runs:

```powershell
.\.venv\Scripts\python.exe eval/ci_checks.py
.\.venv\Scripts\python.exe -m backend.core.export_openapi --check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_benchmark --replay --runs-dir reports/runs/final_remediation --out "$env:TEMP\replay.md"
cd frontend
npm run gen:types
npm run typecheck
npm run build
cd ..
```

   Compare `replay.md` with `eval/RESULTS_FINAL_REMEDIATION.md`, ignoring line endings. Check that there is exactly one
   Alembic head.
4. If Docker is running, start the app, load an old run, and check all six screens. Test accept, edit and reject on a
   multi-unit run built from fake model replies. Check a 375 px wide view and the browser console. Remove test data you
   created, but never the database volume.
5. Review your own diff against every hard rule, then fix what you find.

## Definition of done

- A new translation is reviewed as several separate changes, with COBOL lines read from the source.
- Old saved runs, the old public API and recorded benchmarks still work.
- Every human task has a working tool and plain instructions, and no human result is invented.
- All automated checks pass.
- All work is committed locally on `feat/master-plan-gaps`, and nothing is pushed.

## Final report

Use simple language and these headings:

1. **Done:** one line per gap, with the main files.
2. **Checks:** each command and its real result. Name anything not run, and why.
3. **Only people can do:** who, what, how long, which command.
4. **Paid runs to approve:** exact command and estimated cost.
5. **Known limits and risks.**
6. **Deploy steps:** what to push, and how the API gets updated.
