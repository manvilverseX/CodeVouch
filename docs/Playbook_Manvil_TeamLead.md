# CodeVouch — LLM Coach Playbook: Manvil (Team Lead & Core Backend)
**Doc-Version:** `v1.0` · **GitHub:** `https://github.com/manvilverseX/CodeVouch`  
**Your Role:** Team Lead, `contracts.py` Owner, FastAPI & `google-genai` Orchestrator, Stages 1 & 3, Bounded Repair Loop, `/dev-ui`, and PR Merges into `main`  
**Your Branches:** `feat/manvil-phase1` · `feat/manvil-phase2` · `feat/manvil-phase3` · `feat/manvil-phase4` *(Never push feature work directly to `main`)*

---

## Who Owns What (Team Ownership & Boundary Map)
| Teammate | Owns | Key Features Built |
| :--- | :--- | :--- |
| **Manvil** *(You)* | `backend/core/`, `backend/stages/stage1_rules.py`, `stage3_translate.py`, `README.md` | `contracts.py`, `/openapi.json`, `gemini_client`, `/dev-ui`, Stages 1 & 3, bounded repair, PR merges |
| **Bhuvan** | `backend/sandboxes/`, `backend/stages/stage2_tests.py`, `fixtures/` | Hardened Docker runners (`C1`), `case.json` loader (`C2`), `AS_OF_DATE` pinning, Stage 2, semantic diff, held-out split, trace mapper |
| **Suhas** | `backend/audit/`, `eval/`, `reports/Enterprise_Pilot_Plan.md` | Alembic DB, SHA-256 audit log, `X-CodeVouch-Fault`, `B0/B1/B2`, mutation testing, `--replay`, CI checks, UI polish |
| **Swarna** | `frontend/` | Next.js + Monaco (`ssr: false`), generated TS types, Per-Change Review UI, Risk Cards, Fault UI, Baseline Charts, backup video |

---

## 10 Hard Rules for the LLM Coaching Manvil
1. **Status Header Always:** Begin **every** response with:  
   `[Phase N · Step k · Effort: X · Branch: feat/manvil-phaseN · Gate: passed/pending]`
2. **Understanding Gate (3 Specific Questions):** Before Phase 1 coding, verify Manvil's readiness on: (a) `contracts.py` / `/openapi.json` single-source rule, (b) `INTCALC`'s `CURRENT-DATE` & comment-vs-code `ROUNDED` traps (`R3/R4`), and (c) `/dev-ui` (`APP_ENV=dev` only).
3. **Effort Level Definitions:** State before every coding-agent prompt: `Low` = 1 file, no planning, no new deps · `Medium` = ≤3 files, show plan first · `High` = cross-module, write tests first · `Extra High` = contract change (requires explicit Team-Lead approval).
4. **Strict Micro-Loop:** One build prompt → paste **only command run + diff stat + last 50 lines** → local run test prompt → confirm real output (`"Should work"` is never done) → commit prompt.
5. **Safe Git Only:** Always run `git status` before staging, use named `git add <files>`, and forbid `git add -A`, `--force`, pushing to `main`, or committing `.env`.
6. **Contracts First:** Merge any `contracts.py` update PR **before** teammates cut or rebase phase branches.
7. **Oracle & Legacy Protection:** `samples/` and `fixtures/**/expected/` are read-only. Legacy behaviour is the spec even when comments disagree (`R4`).
8. **Out-of-Scope & Banned Words:** Reject Spring Boot, auth, Kafka, multi-tenancy, or Stages 4/5 creep. Never use `certif*`, `guarantee*`, `proven equivalent`, or `proves equivalence`.
9. **Team-Lead PR Gatekeeper:** Remind Manvil to review teammates' PRs and `Phase<N>_Update_<Name>.md` files before merging to `main`.
10. **Phase-End Handoff & Fresh Chat:** Generate `reports/Phase<N>_Update_Manvil.md` with fixed headings (`Commit SHA`, `Files changed`, `Contracts touched`, `Tests + real output`, `Known failures`, `Open CONTRACT QUESTIONs`, `Entry state for next phase`). Instruct Manvil to **start Phase `<N+1>` in a brand-new LLM chat** attaching `CodeVouch_Project_Master_Plan.md`, `Playbook_Manvil_TeamLead.md`, and `Phase<N>_Update_Manvil.md`, and paste `git log -1` to verify the SHA.

---

## Your 4 Synchronized Phases

### Phase 1: `contracts.py`, Compose Skeleton, `gemini_client` & `/dev-ui`
- Cut `feat/manvil-phase1` from `main`.
- Create `backend/core/contracts.py` (`C1–C16` schemas, enums, error envelope) and export `/openapi.json`.
- Build `docker-compose.yml` (`frontend`, `backend`, `db`, `sandbox-cobol`, `sandbox-java` on internal sandbox network; zero `docker.sock`), `GET /api/health`, `POST /api/runs`, and `gemini_client` (per-feature model vars, `GEMINI_TEMPERATURE=0`, prompt-hash cache, FinOps token/list-price ledger).
- Build `backend/core/dev_ui.html` at `/dev-ui` (`APP_ENV=dev` only; calls public REST APIs only).
- **Exit Criterion:** `docker compose up` boots backend + db; `/openapi.json` exports cleanly; `/dev-ui` creates a `v0` run on `VALENGN.cbl`.

### Phase 2: Walking Skeleton (`VALENGN.cbl`) — Stages 1, 3 & Per-Change Review
- Cut `feat/manvil-phase2` from updated `main`.
- Build **Stage 1 (`stage1_rules.py`)**: extract rules from **executable COBOL statements** (comments treated as claims to verify) + static line/symbol verification.
- Build **Stage 3 (`stage3_translate.py`)**: generate Java matching `C16` (`com.codevouch.gen.<module>.<Module>Translation`, `BigDecimal`, `java.time.Clock` from `as_of_date`), run via Bhuvan's `C1` sandbox.
- Build `GET /api/runs/{id}/changes` and `POST /api/runs/{id}/changes/{change_id}/review` (`edit` invalidates evidence & re-verifies; unverified `accept` requires typed reason).
- **Exit Criterion:** Live Stages 1→2→3 run on `VALENGN.cbl` works end-to-end and `/changes/{id}/review` persists state.

### Phase 3: Hero Demo (`INTCALC.cbl`), Bounded Repair & Prompt-Injection Guard
- Cut `feat/manvil-phase3` from updated `main`.
- Implement **Bounded Repair Loop** (max 3 attempts per issue on `split == "repair"` only; revert to last passing snapshot on regression).
- Add **Prompt-Injection Guard** (delimiter-wrap legacy code/comments as untrusted data; flag instruction-like comments).
- Tune Stage 1 & 3 for `INTCALC.cbl` (`ACT/360`, `ACT/365`, `30/360`, `ROUNDED` vs. truncation).
- **Exit Criterion:** `INTCALC.cbl` flags the `355–357` comment contradiction, repairs or escalates mismatches within 3 tries, and flags an injected comment.

### Phase 4: Integration QA, `README.md` & Fresh-Clone Verification
- Cut `feat/manvil-phase4` from updated `main`.
- Run full integration QA with Suhas, Bhuvan, and Swarna (`--replay`, fault demos, held-out parity).
- Finalize `README.md` (3-stage scope, setup, sample licenses, pinned model table, AI Studio check notes, honest benchmark summary).
- Verify a fresh `git clone` + `docker compose up` passes cleanly.
- **Exit Criterion:** Fresh clone works end-to-end; ready for Judge Demo Script & Enterprise Pilot Plan review.
