# TASK: fix and finish the work on `feat/master-plan-gaps`

Continue in `C:\CodeVouch` on the existing branch `feat/master-plan-gaps`. An independent review ran your code. All
existing tests pass in the working folder, yet several features are broken, unused or missing. Your last report listed
them as done. Fix every item below.

## Rules

All hard rules in `gemini-hydrogen-prompt.md` still apply. Read that file again first. In particular:

- Do not push, merge, force-push, reset, rebase or amend. Add new local commits only, with no AI credit.
- Make no paid or live Gemini or Vertex call. Never print or commit `.env` or a key.
- Never invent human results. Do not edit `samples/`, `eval/mutants/`, existing `fixtures/`, old `reports/` or the
  master plan.
- Leave these untracked files alone: `claude-code-prompt.md`, `design-ref/`, `gemini-hydrogen-prompt*.md`.
- Never use `git add -A`. Banned words in `eval/ci_checks.py` still apply.

**Definition of "done" for this task:** the feature is used by the app or a command, a test fails without it, and you
ran that test. A file that exists but nothing calls is not done.

For each bug, first write a test that fails, then fix it. Work in the order below and commit after each part.

## Part A: broken now

**A1. The last commit crashes every live run.** In commit `ba9c540`, `stage3_translate.py` contains
`sources.files.get(...)`, but `sources` is a dict. The fix, `sources.get(...)`, sits uncommitted in the working folder.
Commit it first. At the end, test a clean copy of the commit and not only the working folder (see Part F).

**A2. The Trace screen shows only the first piece of the Java.** `Trace.tsx` calculates `wholeJava` but never uses it.
`javaLines` still reads `change.java_code`, which is now one slice. The "save files" feature near line 522 also builds one
file per unit with the same file name. Use the whole Java in both places.

**A3. Java line numbers are wrong after an edit.** In `app.py`, the edit code advances with `offset_line = end_line + 1`,
although a slice normally starts on the line where the previous one ended. In a three-method test file of 14 lines, the
last unit claimed lines 11 to 17. The error grows with each unit. Write one shared function in `change_units.py` that
calculates ranges from the whole file, and use it for both new runs and edits. Ranges of neighbouring units must not
overlap, must cover the file, and must stay inside it. Start a unit on its own first real line.

**A4. Links are made with old line numbers after an edit.** The edit code calls `link_diff_to_java_unit(d, run.changes)` with
the units from before the edit. Calculate the new units first, then link.

**A5. The screen is out of date after an edit.** The server changes the other units to `rechecked`, but `useCase.ts` replaces
only the edited unit. The others still look accepted until the page is reloaded. Return the full updated run state
in the review response, or reload the run after a review. Support the old API too.

**A6. The review response reports false values.** `ChangeReviewResponse` has `java_code`, `human_accepted`,
`accepted_change_count` and `total_change_count`, but `_review_change` never sets them. A real accept returned
`accepted_change_count: 0`. Fill them in, or remove them.

**A7. `fixtures_v2/` cannot be used.**
- Both `split.json` files fail `load_split_manifest` because five required fields are missing, including `seed`.
- INTCALC inputs use account types `S`, `C` and `M`. Valid types are `CC`, `CD`, `CH`, `LN`, `MG`, `MM` and `SV`, so loading
  fails.
- VALENGN inputs use the codes `ACCT`, `DATE`, `AMT ` and `TXN `. The program knows only `VACT`, `VDAT`, `VAMT`, `LUHN` and
  `FULL`. Apart from the three `FULL` cases, every input only tests "unknown function".

Rebuild both sets. Read the valid codes, account fields, status values and the `FULL` input layout from the COBOL and
copybooks. Write a small generator script that uses `build_split_manifest` and `save_split_manifest`, so the split follows
the existing hash method. Each module needs at least 10 held-out and 10 repair inputs. Cover every function code and account
type, valid and invalid values, half-cent rounding, zero and negative balances, month ends, leap days, inactive
accounts, several accounts per file, and a statement date after the run date. Check how old tests depend on case IDs.
Add a test that loads both sets through the same code the benchmark uses with `--fixtures-dir fixtures_v2`. If Docker
runs, run the unmodified COBOL on all inputs. Each input must give a usable result, and the set must reach more
paragraphs than one.

**A8. The INTCALC sign rule does not cover the real bug.** The failing value is the number of days. In COBOL,
`WS-DAYS-IN-PERIOD` is `PIC S9(5)` and is signed. It is moved to the report field `WS-RD-DAYS PIC ZZ,ZZ9`, which has no
sign position, so `-1` prints as `1`. Your new rule speaks only about unsigned `PIC 9(n)` fields. Extend it in general
terms: a numeric edited picture without `+`, `-`, `CR` or `DB` prints no sign when a negative value is moved to it. Do
not name INTCALC fields or test inputs in the prompt.

**A9. The demo runbook was overwritten.** `docs/DEMO_RUNBOOK.md` lost its preparation steps, offline steps, backup command,
the warning about `docker compose down -v`, and its table of errors and fixes. Restore the version from `origin/main`,
update it where needed, and add the 3-minute video shot list as a new section. Every step in the shot list must match
the current screens.

## Part B: finish the change units

1. **Splitter faults.** These cases failed or look wrong, so add tests:
   - Markers on methods inside a nested class are lost.
   - Adjacent unmarked helper methods each become a unit. The saved INTCALC translations have about 28 methods, so a
     reviewer would face a long list of small formatting helpers. Join neighbouring unmarked helpers into one unit
     named "Shared helper code", and keep it honest by marking it `unmapped`.
   - `@cobol` must not be found inside a string.
   - Check field initialisers with parentheses, arrays, lambdas and anonymous classes, static blocks, constructors, enums
     and records.
   - Test with the saved INTCALC and VALENGN Java after adding markers. The current test on saved files proves nothing,
     because without markers the splitter returns the whole file as one slice.
2. **Show what was checked.** The frontend never uses `mapping_basis`, `unresolved_paragraphs`, `unlinked_rule_ids`,
   `candidate_lines` or `human_accepted`. On Review, show for each unit its COBOL lines, linked rules and link basis. Use
   this wording or similar: "Named by the translator. We checked that this paragraph exists." Show unmapped units,
   unknown names and rules linked to no unit. Show "X of N changes accepted" and the program's overall state.
3. **Trace.** Clicking a unit highlights its Java range and COBOL lines. Clicking a difference also highlights its linked Java
   range when one exists. Keep these links visibly different from the older name-matching aid.
4. **Ledger.** Record the whole-file Java hash in `stage3_completed` as well as in review events. Old ledgers must still
   verify.
5. **Remove repetition.** The same "count each result once" loop exists in five places. Use one backend helper and one
   frontend helper.
6. **Real tests.** `test_multi_unit_review_edit_invalidates_accepted_keeps_rejected_and_outage_safe` does not call the review
   API, although its name says so. Replace it with tests that save a run with three units and call the real API:
   - accepting one unit leaves the program not accepted; accepting all makes it accepted
   - editing B sends the complete rebuilt file to the sandbox, moves accepted A to `rechecked`, and keeps rejected C rejected
   - every Java range is correct after the edit
   - a sandbox outage changes nothing, including the ledger
   - failed compilation leaves the evidence invalid, and accepting then needs a reason
   - parity results are counted once
   - an old one-unit run from `deploy/sample_runs.json` loads, can be reviewed, and its ledger verifies

## Part C: human tools that work

1. **Timed check.** `manual_check.py` compares the answer with files in an `expected` folder. No such folder exists, so every
   correct answer is saved as wrong. Ask for named answers, such as interest and days per account, or result code and
   error code. After the timer stops, get the real result by running the COBOL sandbox, then compare values exactly.
   "Contains the text" is not a comparison. If the sandbox is off, save nothing and say so before the timer starts.
   Never overwrite an earlier session. Accept `--fixtures-dir`. Show the recorded time on the Baseline screen only
   when a real record exists.
2. **Rule labels.** The command in `docs/HUMAN_TASKS.md` fails with `unrecognized arguments: --module INTCALC`. Read
   `eval/adjudicate_stage1.py --help`, then write the full sequence: prepare packet, label, reconcile with `--gt1` and `--gt2`,
   adjudicate, score. INTCALC needs two new people. Run every command in the guide with temporary test data, in a test.
3. **Human-accepted parity.** `acceptance.py` has no command, no tests and no caller. Finish it:
   - Add a command to list runs waiting for review, record a decision per unit, and verify records.
   - Refuse an empty reviewer name, unknown run, wrong hash, missing units or duplicate units.
   - Save whole Java, units and evidence for B0, B1 and B2. Today only B2 keeps them.
   - Make `run_benchmark` report automatic parity and human-accepted parity separately, with accepted, rejected and
     unreviewed counts. Without records, show "Not recorded (0 of N reviewed)".
   - The old `final_remediation` replay must stay identical.
   - Add this task to `docs/HUMAN_TASKS.md`. It is missing there.
4. **Vertex check.** The guide says to put settings in `.env`, but `vertex_smoke.py` does not read `.env`. Give a command that
   really works, for example inside the backend container, and explain the Google sign-in it needs. Check
   the real names of the settings in `gemini_client.py`. Never print the project ID or credentials.
5. **Guide.** Rewrite `docs/HUMAN_TASKS.md` for someone who is not a programmer. Use realistic times.

## Part D: documents

These were not updated at all: `README.md`, `docs/COMPLIANCE.md` and `frontend/src/data/feature-status.ts`. README still says
"One change per program" and describes the old model setup. Update the three files and the related lines in `docs/DEPLOYMENT.md`.
Mark human tasks as pending. State that the new prompts have not been measured with a live run. Keep recorded benchmark
tables unchanged, because they belong to the older prompts.

## Part E: test like a user

1. Start the app and look at it in a browser. Use Docker Compose if Docker runs. If not, run the backend with a temporary SQLite
   file and fake model and sandbox replies, plus the frontend. Never use the real database volume for fake data.
2. Check with an old one-unit run and a new multi-unit run: Trace shows the whole Java, unit highlighting works, accept, edit
   and reject update all units without a reload, and the counts are right.
3. Check at 1440 px and 375 px wide, by keyboard, with no console errors.
4. If Docker runs, perform one real edit on a saved VALENGN run and measure Java mutation on already saved Java with the new inputs.
   Save results in a new folder and report the real score. This uses no Gemini.

## Part F: final check on a clean copy

The last commit passed only because of an uncommitted line. So test what is committed:

```powershell
git status --short
git worktree add "$env:TEMP\codevouch-check" HEAD
```

In that copy, using the main folder's Python environment, run the full `pytest -q`, `eval/ci_checks.py`, the OpenAPI check and the
benchmark replay. Compare the replay with `eval/RESULTS_FINAL_REMEDIATION.md`. Then run `npm ci`, `npm run gen:types`,
`npm run typecheck` and `npm run build` there. Make sure Python imports from the clean copy, not from `C:\CodeVouch`.
Afterwards remove only that copy with `git worktree remove "$env:TEMP\codevouch-check"`.

Any code change after this check means you must run it again.

## Final report

Use plain language. Give one table with a row for each item (A1 to A9, B1 to B6, C1 to C5, D, E, F) and these columns: status
(done, partly done or not done), the test or check that shows it, and what is left. Then list:

1. The exact final lines of the full test run on the clean copy.
2. Everything you could not check, and why.
3. What only people can do.
4. Paid runs you suggest, with command and estimated cost. Do not run them.

Do not write "done" for anything you did not run.
