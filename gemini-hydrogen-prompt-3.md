# TASK: final fixes on `feat/master-plan-gaps`

Continue in `C:\CodeVouch` on the existing branch `feat/master-plan-gaps` (last commit `581b7a6`). An independent review
confirmed most of your second round: the split units, edits, line ranges, whole-Java view and the new inputs work. The new inputs
also ran correctly in the real COBOL sandbox. The items below are still wrong. Fix only these.

All hard rules in `gemini-hydrogen-prompt.md` still apply. Read them again. Do not push, merge or amend. Make no Gemini or
Vertex call. Never invent human results. Stage named files only. Leave the untracked prompt files and `design-ref/` alone.
Write a failing test first for each item.

## 1. Most important: the labelling tool invents human agreement

In `eval/adjudicate_stage1.py` you added a branch to `reconcile_ground_truth`. Without `--pairs`, it marks two rules as
`agreed: true` whenever their line numbers overlap. In a test, one person wrote "rounded half away from zero" and the other wrote
"bankers rounding, half to even". The tool said they agreed. It also silently dropped a rule that only one person found.
This breaks contract C6, and it would produce a false accuracy score.

- Remove that branch. Overlapping lines may only suggest a pair. Only people decide agreement.
- Without `--pairs`, write a pairs file listing suggested pairs with both statements, `agreed` left empty, and every rule
  that has no partner. Then stop and explain the next step. Never replace an existing file.
- With `--pairs`, every rule from both people needs a decision. Refuse an unfinished file. Report rules found by one person
  openly, and never drop them silently.
- Scoring must refuse labels that are not agreed by two different named people.
- Your test `test_adjudicate_stage1_documented_cli_sequence` approved the wrong behaviour. Rewrite it, and add the contradicting
  example above.
- In `docs/HUMAN_TASKS.md`, write the result to a new file. The current command overwrites
  `eval/ground_truth/intcalc_rules.json`.

## 2. The timed manual check never works

Tested with the real sandbox: two correct answers were both saved as `matched_expected: false`.

- Sandbox outputs are base64. `manual_check.py` reads them without decoding. Use the existing helpers in `stage3_translate.py`, such as
  `legacy_channel_text`.
- `SandboxClient.health()` returns `"unreachable"` and does not raise an error. Your code ignores the returned value, so a person
  can work for 15 minutes and then lose the session. Continue only when the value is `"ok"`. Your test used a fake
  that raises an error, which the real client never does.
- The command in the guide runs on Windows, but the sandboxes have no port on the computer and accept only the
  backend container. Give a command that works, for example `docker compose run` with the project folders mounted, so that the
  record is saved in `reports/manual_checks/` on the computer. Do not publish sandbox ports and do not weaken the sandbox
  network. The backend container must also see this folder, because the Baseline screen reads it.
- A valid VALENGN input has an empty error code. The tool refuses an empty answer, so a correct answer cannot be saved. Let the
  person confirm "no error code".
- Keep the minus sign of a negative interest amount. It is removed now.
- The real report row is `BNKA000100000001 SV $1,000.00 5.000000 ACT/365 14 $1.92 $1,001.92`. The last number is the new
  balance and not the interest. Read columns by position or with the parser in `semantic_diff.py`, and test with this row.
  Your code takes the last number as interest.
- If COBOL returns no usable result, save nothing and say so.

## 3. Human-accepted parity is always "Not recorded"

- The guide saves decisions to `reports/artifacts/v2_suite/acceptance.jsonl`, but `run_benchmark --human-acceptance` reads
  `<runs-dir>/acceptance.jsonl`. Use one location everywhere, and check that the ledger cannot be counted as a benchmark run.
- The column "Human-Accepted Parity" shows how many runs were accepted, not their parity. Show held-out inputs matched out of total
  for accepted runs only, next to automatic parity for all runs.
- Require a reason for every rejection, and for accepting a run without full parity. Refuse unknown unit IDs.
- Test the exact commands from the guide, in order, with temporary data.

## 4. Tests write into the real evidence folder

Running `pytest` now creates folders in `reports/artifacts/`, such as `test_b0_runs_once_without_retr0` and `runs`. The cause is the
new saving code in `eval/baselines.py`, which uses a fixed path. Derive the folder from the given runs folder, or pass it in,
so tests stay in their temporary folder. Then delete only the `test_*` folders and the `runs` folder in
`reports/artifacts/`, after checking that they contain only test data and are not tracked by git. Do not touch `remediation` or
folders named with a run ID. Add a test that the real folder does not change.

## 5. Old accepted runs show "0 accepted"

Old saved runs have no stored counts. The API then sends `accepted_change_count: 0` and `human_accepted: false`, even if the change
was accepted. The Review screen trusts those values. Calculate all three values from the units each time a run is returned.
Test with an old run whose only unit is accepted.

## 6. Trace keeps an old Java highlight

`javaFocus` changes only through the drop-down list. Clicking a row on the parity board, or arriving from another screen, leaves
the old Java range and its "checked link" text on screen next to a different COBOL line. Set or clear it together with the target
everywhere. Clicking a board row must highlight the linked Java range when there is one.

Also fix the 375 px overlap on Baseline that you reported, if your branch or the current page causes it.

## 7. Use Docker now

Docker Desktop is installed. Start the stack with `docker compose up --build -d --wait`. Never use `down -v`, because it deletes
saved runs. Then:

1. Run the timed check once with each module to a temporary folder, and confirm that a correct answer matches. Do not save a
   record under `reports/manual_checks/`, because that would look like a real human result.
2. Open the app on a saved run. Check the six screens, and confirm that old runs still load and their ledgers verify.
3. Test an edit through the real sandbox on a new temporary run with several units, not on a saved run. Use a separate temporary
   database so that no test data enters the real one.
4. Run Java mutation on the saved Java in `reports/artifacts/remediation/` with inputs from `fixtures_v2/`. Save the result in a new
   folder in `reports/runs/`, name which Java was used, and report the real score. Do not compare it directly with 43% and
   59%, because those belong to other translations.

Independent results for comparison, using saved Java `rem-valengn-B2-1` and `rem-intcalc-B2-1` with `fixtures_v2/`: VALENGN matched
19 of 20 and INTCALC 18 of 20. One INTCALC difference is the known missing sign rule (`17` against `-17`). These files are old
translations, so these differences are expected. Do not edit them.

## 8. Finish

Commit everything, then repeat the clean-copy check from `gemini-hydrogen-prompt-2.md`, Part F. Update `docs/COMPLIANCE.md` and
`docs/HUMAN_TASKS.md` where this work changes them.

Report in plain language: one row per item (1 to 8) with status, test and what is left. Include the exact last lines of the full test
run on the clean copy, the real mutation scores, and anything you could not check. Do not write "done" for anything you did
not run.
