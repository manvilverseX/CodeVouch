"""Focused tests for the audit Top-5 fixes: C3 comparator, C15 partition, benchmark fairness, C8 evidence."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from backend.core.contracts import (
    CanonicalFixture,
    DiffKind,
    ExtractedRule,
    FixtureSplit,
    OutputChannel,
    ParityVerdict,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLocation,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.semantic_diff import compare_interest_rpt
from backend.stages.repair_loop import SplitManifestGuardError, run_bounded_repair
from backend.stages.stage3_translate import (
    _format_stage3_prompt,
    c16_translation_spec,
    compare_case_outputs,
    translate_and_verify,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "fixtures"

HEADER = (
    " INTEREST ACCRUAL REPORT\n"
    " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE\n"
)
COBOL_RPT = HEADER + " BNKA000100000004 LN              $100.00     01.800000% 30/360      1               $0.01          $100.01 \n"
JAVA_RPT = HEADER + " BNKA000100000004 LN              $100.00     01.800000% 30/360      1               $0.00          $100.00 \n"
TRACE = "PROGRAM-ID: INTCALC\tLine: 571\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST\tSource: 'INTCALC.cbl'\n"

JAVA = """package com.codevouch.gen.intcalc;
import java.math.BigDecimal; import java.math.RoundingMode; import java.time.Clock;
public class IntcalcTranslation { // VERSION: __VER__
  public static void main(String[] args) { BigDecimal x = BigDecimal.ONE; Clock c = Clock.systemUTC(); } }
"""


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _case(case_id: str) -> CanonicalFixture:
    path = FIXTURES / case_id.split("-")[0] / case_id / "case.json"
    return CanonicalFixture.model_validate(json.loads(path.read_text(encoding="utf-8")))


# --- Item 1: copybook-aware INTEREST.RPT comparator wired into the shared parity path -------------


def test_interest_rpt_parity_is_field_level_with_pic_kind_and_cobol_line():
    parity = compare_case_outputs(
        module="INTCALC",
        case_id="INTCALC-0004",
        channel=OutputChannel.INTEREST_RPT,
        legacy_outputs={"INTEREST.RPT": _b64(COBOL_RPT), "trace": _b64(TRACE)},
        candidate_outputs={"out/INTEREST.RPT": _b64(JAVA_RPT)},
    )
    assert parity.verdict == ParityVerdict.MISMATCH
    by_field = {d.field: d for d in parity.diffs}
    assert set(by_field) == {"INT-AMT", "NEW-BAL"}
    int_amt = by_field["INT-AMT"]
    assert (int_amt.legacy, int_amt.candidate, int_amt.pic) == ("$0.01", "$0.00", "S9(13)V99")
    assert int_amt.record == 1  # first account detail record of the report
    assert int_amt.kind == DiffKind.ROUNDING
    assert int_amt.legacy_source == SourceLocation(file="INTCALC.cbl", line=571)


def test_real_gnucobol_detail_line_without_percent_sign_is_parsed_field_by_field():
    # Verbatim INTEREST.RPT line from the live GnuCOBOL sandbox for INTCALC-0004 (rate has no '%').
    legacy = HEADER + " BNKA000100000004 LN              $100.00   1.800000  30/360       1              $0.01             $100.01\n"
    candidate = legacy.replace("$0.01 ", "$0.00 ").replace("$100.01", "$100.00")
    parity = compare_case_outputs(
        module="INTCALC", case_id="INTCALC-0004", channel=OutputChannel.INTEREST_RPT,
        legacy_outputs={"INTEREST.RPT": _b64(legacy)}, candidate_outputs={"out/INTEREST.RPT": _b64(candidate)},
    )
    assert [(d.field, d.pic, d.kind) for d in parity.diffs] == [
        ("INT-AMT", "S9(13)V99", DiffKind.ROUNDING),
        ("NEW-BAL", "S9(13)V99", DiffKind.ROUNDING),
    ]


def test_negative_day_count_is_one_sign_difference_and_the_percent_sign_is_ignored():
    # Live run b2e780ee, INTCALC-GEN-0002: the statement date is after the run date. COBOL's unsigned
    # DAYS field drops the sign; the Java printed it, with a '%' that COBOL leaves out.
    legacy = " 9876543210987654 LN          $250,000.00   6.250000  30/360       1              $0.00         $250,000.00"
    candidate = legacy.replace("6.250000 ", "6.250000%").replace("      1  ", "     -1  ")
    parity = compare_interest_rpt(
        case_id="INTCALC-GEN-0002",
        legacy=legacy,
        candidate=candidate,
        legacy_sources={"DAYS": SourceLocation(file="INTCALC.cbl", line=435)},
    )
    assert [(d.field, d.legacy, d.candidate, d.kind) for d in parity.diffs] == [("DAYS", "1", "-1", DiffKind.SIGN)]
    assert parity.diffs[0].legacy_source.line == 435

    # A line that cannot be read field by field follows the same rule for '%'.
    broken = compare_interest_rpt(case_id="X", legacy=legacy, candidate=candidate.replace("     -1", "    n/a"))
    assert [(d.legacy, d.candidate) for d in broken.diffs] == [("1", "n/a")]


def test_interest_rpt_trailing_whitespace_and_crlf_still_match_and_missing_trace_is_harmless():
    parity = compare_case_outputs(
        module="INTCALC",
        case_id="INTCALC-0004",
        channel=OutputChannel.INTEREST_RPT,
        legacy_outputs={"INTEREST.RPT": _b64(COBOL_RPT.replace("\n", "   \r\n"))},
        candidate_outputs={"out/INTEREST.RPT": _b64(COBOL_RPT)},
    )
    assert parity.verdict == ParityVerdict.MATCH and parity.diffs == []


def test_valengn_stdout_parity_is_unchanged():
    out = "RESULT=Y\nERROR_CODE=    \n"
    same = compare_case_outputs(
        module="VALENGN", case_id="V", channel=OutputChannel.STDOUT,
        legacy_outputs={"stdout": _b64(out)}, candidate_outputs={"stdout": _b64(out)},
    )
    diff = compare_case_outputs(
        module="VALENGN", case_id="V", channel=OutputChannel.STDOUT,
        legacy_outputs={"stdout": _b64(out)}, candidate_outputs={"stdout": _b64("RESULT=N\nERROR_CODE=    \n")},
    )
    assert same.verdict == ParityVerdict.MATCH
    assert diff.verdict == ParityVerdict.MISMATCH and diff.diffs[0].record == 1


# --- Item 2: C15 repair / held-out partition in Stage 3 and the repair loop -------------------------


def _intcalc_sandbox(seen_java_cases: list[str], *, java_report: str = JAVA_RPT):
    def handler(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        ok = dict(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=1)
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(**ok)
        if target == "cobol":
            return SandboxRunResponse(**ok, outputs={"INTEREST.RPT": _b64(COBOL_RPT)})
        seen_java_cases.append(json.loads(base64.b64decode(req.workdir_files["case.json"]))["case_id"])
        return SandboxRunResponse(**ok, outputs={"out/INTEREST.RPT": _b64(java_report)})

    return SandboxClient(handler=handler)


def test_stage3_repairs_only_on_repair_split_and_scores_heldout_once_on_final_code():
    fixtures = [_case(f"INTCALC-{n:04d}") for n in range(1, 11)]
    heldout = {fx.case_id for fx in fixtures if fx.split == FixtureSplit.HELDOUT}
    assert heldout == {"INTCALC-0004", "INTCALC-0005", "INTCALC-0010"}
    prompts: list[str] = []

    def sdk(_model, prompt, _t, _s):
        prompts.append(prompt)
        return JAVA.replace("__VER__", f"V{len(prompts)}"), 10, 10

    seen: list[str] = []
    changes, _ = translate_and_verify(
        module="INTCALC", run_id="run-c15", rules=[], fixtures=fixtures,
        gemini_client=GeminiClient(sdk_caller=sdk, sleep_fn=lambda _: None),
        sandbox_client=_intcalc_sandbox(seen), enable_repair=True,
    )
    # 1 translation + 3 bounded repair attempts; no prompt mentions a held-out case.
    assert len(prompts) == 4
    assert not any(cid in p for p in prompts for cid in heldout)
    # Held-out cases ran exactly once each, after every repair-split run.
    first_heldout = min(i for i, cid in enumerate(seen) if cid in heldout)
    assert sorted(seen[first_heldout:]) == sorted(heldout)
    assert [r.case_id for r in changes[0].parity_results][-3:] == ["INTCALC-0004", "INTCALC-0005", "INTCALC-0010"]
    assert changes[0].evidence_valid is False


def test_repair_loop_fails_closed_on_heldout_case_relabelled_as_repair():
    spoofed = _case("INTCALC-0004").model_copy(update={"split": FixtureSplit.REPAIR})
    calls: list[str] = []
    with pytest.raises(SplitManifestGuardError, match="INTCALC-0004"):
        run_bounded_repair(
            run_id="run-spoof", module="INTCALC", initial_java_code=JAVA, fixtures=[spoofed],
            sources={"INTCALC.cbl": ["       GOBACK."]},
            gemini_client=GeminiClient(sdk_caller=lambda *a: calls.append("x") or ("", 1, 1), sleep_fn=lambda _: None),
            sandbox_client=_intcalc_sandbox([]),
        )
    assert calls == []  # stopped before any repair prompt was sent


def test_repair_loop_fails_closed_without_a_frozen_split_manifest(tmp_path):
    with pytest.raises(SplitManifestGuardError):
        run_bounded_repair(
            run_id="run-nomanifest", module="INTCALC", initial_java_code=JAVA, fixtures=[_case("INTCALC-0001")],
            sources={"INTCALC.cbl": ["       GOBACK."]},
            gemini_client=GeminiClient(sdk_caller=lambda *a: ("", 1, 1), sleep_fn=lambda _: None),
            sandbox_client=_intcalc_sandbox([]), fixtures_dir=tmp_path,
        )


def test_repair_prompt_carrying_a_heldout_case_id_is_blocked():
    # COBOL source text that names a held-out case would put it in the repair prompt.
    with pytest.raises(SplitManifestGuardError, match="INTCALC-0010"):
        run_bounded_repair(
            run_id="run-leak", module="INTCALC", initial_java_code=JAVA, fixtures=[_case("INTCALC-0001")],
            sources={"INTCALC.cbl": ["      * see INTCALC-0010"]},
            gemini_client=GeminiClient(sdk_caller=lambda *a: ("", 1, 1), sleep_fn=lambda _: None),
            sandbox_client=_intcalc_sandbox([]),
        )


# --- Item 3: benchmark fairness and held-out scoring --------------------------------------------------


@pytest.mark.parametrize("module", ["INTCALC", "VALENGN"])
def test_every_arm_gets_the_same_c16_and_c2_spec(module):
    from eval.baselines import build_c16_prompt

    spec = c16_translation_spec(module)
    assert spec in build_c16_prompt(module, "       GOBACK.", {})
    stage3 = _format_stage3_prompt(module, "p", "C", "<src/>", [])
    assert spec in stage3
    # Module answer-key notes that B0/B1 never saw are gone from the B2 prompt.
    for hint in ("even if comments say otherwise", "MONEY-MARKET/CD", "if D1=31"):
        assert hint not in stage3


def test_benchmark_loads_all_canonical_cases_with_heldout_from_split_json():
    from eval.baselines import load_canonical_cases

    cases, split_sha = load_canonical_cases("INTCALC")
    assert len(cases) == 10
    assert sorted(c["case_id"] for c in cases if c["split"] == "heldout") == ["INTCALC-0004", "INTCALC-0005", "INTCALC-0010"]
    assert split_sha == json.loads((FIXTURES / "INTCALC" / "split.json").read_text(encoding="utf-8"))["integrity_sha256"]


def test_benchmark_rejects_fixtures_whose_split_disagrees_with_split_json(tmp_path):
    import shutil

    from eval.baselines import load_canonical_cases

    shutil.copytree(FIXTURES / "INTCALC", tmp_path / "INTCALC")
    case_path = tmp_path / "INTCALC" / "INTCALC-0004" / "case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["split"] = "repair"
    case_path.write_text(json.dumps(case), encoding="utf-8")
    with pytest.raises(ValueError, match="split.json"):
        load_canonical_cases("INTCALC", tmp_path)


def test_live_benchmark_refuses_a_case_set_with_no_heldout_cases(tmp_path):
    from eval.run_benchmark import main

    rc = main(["--live", "--run-id", "x", "--runs-dir", str(tmp_path), "--cases", str(REPO / "eval/mutants/INTCALC/cases.json")])
    assert rc == 2
    assert list(tmp_path.glob("*.jsonl")) == []


def test_thinking_tokens_count_as_completion_tokens(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    genai = ModuleType("google.genai")
    genai.types = SimpleNamespace(GenerateContentConfig=lambda **kw: kw)
    monkeypatch.setitem(sys.modules, "google", ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    client = GeminiClient()
    usage = SimpleNamespace(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=300)
    fake = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: SimpleNamespace(text="ok", usage_metadata=usage)))
    monkeypatch.setattr(client, "_get_client", lambda: fake)
    assert client._call_sdk("gemini-2.5-flash", "p", 0.0, 42) [:3] == ("ok", 100, 320)


# --- Item 4: C8 evidence digests --------------------------------------------------------------------


def test_evidence_digests_are_deterministic_and_order_sensitive():
    from backend.core.evidence import fixtures_digest, rules_digest, sha256_text

    a, b = _case("INTCALC-0001"), _case("INTCALC-0002")
    assert fixtures_digest([a, b]) == fixtures_digest([_case("INTCALC-0001"), _case("INTCALC-0002")])
    assert fixtures_digest([a, b]) != fixtures_digest([b, a])
    assert sha256_text("x\r\ny") == sha256_text("x\ny")
    assert rules_digest([]) == rules_digest([]) and len(rules_digest([])) == 64


def test_evidence_payloads_are_canonical_and_hash_into_the_chain_deterministically():
    # The end-to-end chain check over these payloads is in test_stage2_wiring (audit "verified" is True).
    from backend.audit.ledger import GENESIS_PREV_HASH, canonical_json, compute_event_hash
    from backend.core.evidence import fixture_evidence

    payload = fixture_evidence([_case("INTCALC-0001"), _case("INTCALC-0004")], module="INTCALC", fixtures_dir=FIXTURES)
    assert payload["repair_case_ids"] == ["INTCALC-0001"] and payload["heldout_case_ids"] == ["INTCALC-0004"]
    assert len(payload["fixtures_sha256"]) == 64 and len(payload["split_manifest_sha256"]) == 64
    body = {"run_id": "r", "seq": 0, "event_type": "stage3_completed", "payload": payload}
    canonical_json(body)  # no floats, serializable
    assert compute_event_hash(GENESIS_PREV_HASH, body) == compute_event_hash(GENESIS_PREV_HASH, json.loads(json.dumps(body)))
