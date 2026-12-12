"""Tests for Stage 1 rule extraction and 1-based physical line/symbol verification."""

from __future__ import annotations

import json

from backend.core.contracts import RULE_ID_REGEX, RuleCategory
from backend.core.gemini_client import GeminiClient
from backend.stages.stage1_rules import extract_rules, load_module_sources


def test_load_valengn_and_copybook_readonly() -> None:
    sources = load_module_sources("VALENGN")
    assert "VALENGN.cbl" in sources
    assert "ERRCODES.cpy" in sources
    assert len(sources["VALENGN.cbl"]) == 447


def test_stage1_extract_and_static_verify_valengn() -> None:
    payload = {
        "rules": [
            {
                "statement": "Dispatches validation functions by LS-FUNCTION-CODE (VACT, VDAT, VAMT, LUHN, FULL).",
                "category": "validation",
                "lines": [{"file": "VALENGN.cbl", "start": 159, "end": 175}],
                "risk_flags": [],
                "comment_claims": [],
            },
            {
                "statement": "Comment-only claim should fail static verification.",
                "category": "validation",
                "lines": [{"file": "VALENGN.cbl", "start": 180, "end": 185}],
                "risk_flags": [],
                "comment_claims": ["Comment header only"],
            },
            {
                "statement": "Out-of-bounds citation should fail static verification.",
                "category": "status",
                "lines": [{"file": "VALENGN.cbl", "start": 900, "end": 910}],
                "risk_flags": [],
                "comment_claims": [],
            },
        ]
    }
    prompts_seen: list[str] = []

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        return json.dumps(payload), 1500, 300

    gemini = GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None)
    rules, ledger = extract_rules(module="VALENGN", run_id="run-s1", gemini_client=gemini)

    assert len(prompts_seen) == 1
    assert "EXECUTABLE COBOL STATEMENTS" in prompts_seen[0]
    assert "Do NOT mint rule IDs" in prompts_seen[0]
    assert ledger.stage == "stage1"
    assert len(rules) == 3

    r1, r2, r3 = rules
    assert r1.rule_id == "R-VALENGN-001"
    assert r1.category == RuleCategory.VALIDATION
    assert r1.static_verified is True
    assert "EVALUATE" in r1.verified_symbols
    assert "LS-FUNCTION-CODE" in r1.verified_symbols

    assert r2.rule_id == "R-VALENGN-002"
    assert r2.static_verified is False
    assert any("comment_or_blank_only" in f for f in r2.risk_flags)

    assert r3.rule_id == "R-VALENGN-003"
    assert r3.static_verified is False
    assert any("line_out_of_bounds" in f for f in r3.risk_flags)
    import re

    assert all(re.match(RULE_ID_REGEX, r.rule_id) for r in rules)


def test_stage1_prompt_distinguishes_static_facts_from_inferred_execution() -> None:
    from backend.stages.stage1_rules import _format_stage1_prompt

    prompt = _format_stage1_prompt("VALENGN", "<UNTRUSTED_LEGACY_CODE>\n1:        GOBACK.\n</UNTRUSTED_LEGACY_CODE>")
    assert "statically observed" in prompt
    assert "inferred runtime execution behaviour" in prompt
    assert "WORKING-STORAGE" in prompt
    assert "LINKAGE" in prompt
    assert "without claiming runtime data-flow verification from static source alone" in prompt
    # Zero hardcoded module-specific business hints in Stage 1 general instruction
    assert "WS-LUHN-LENGTH" not in prompt
    assert "00081" not in prompt


def test_stage1_static_facts_and_grounding_checks() -> None:
    from backend.core.contracts import SourceLineRange
    from backend.stages.stage1_rules import analyze_cobol_static_facts, load_module_sources, verify_rule_static

    valengn_sources = load_module_sources("VALENGN")
    facts = analyze_cobol_static_facts(valengn_sources)
    assert "ERR-INVALID-ACCT-NUM" in facts.data_items
    assert facts.data_items["ERR-INVALID-ACCT-NUM"].file == "ERRCODES.cpy"
    assert "WS-LUHN-LENGTH" in facts.ws_uninitialized_numeric
    assert any(
        r["caller"] == "1000-VALIDATE-ACCOUNT-NUMBER"
        and r["callee"] == "4100-CALCULATE-LUHN"
        and r["variable"] == "WS-LUHN-LENGTH"
        for r in facts.ws_uninitialized_callee_risks
    )
    assert any(m["target"] == "LS-INPUT-DATA" and m["line"] == 439 for m in facts.linkage_mutations)

    # Copybook symbol resolution & static flags on real executable lines
    syms, ok, flags = verify_rule_static(
        [SourceLineRange(file="VALENGN.cbl", start=202, end=237)],
        valengn_sources,
        statement="Uses ERR-INVALID-ACCT-NUM and calls 4100-CALCULATE-LUHN.",
        facts=facts,
    )
    assert ok is True
    assert "ERRCODES.cpy:ERR-INVALID-ACCT-NUM" in syms
    assert any("static_ws_no_value_dependency:WS-LUHN-LENGTH->4100-CALCULATE-LUHN" in f for f in flags)

    # Statement naming an ungrounded COBOL identifier fails static grounding
    _syms2, ok2, flags2 = verify_rule_static(
        [SourceLineRange(file="VALENGN.cbl", start=202, end=208)],
        valengn_sources,
        statement="Checks WS-BOGUS-FIELD before rejecting.",
        facts=facts,
    )
    assert ok2 is False
    assert "statement_identifier_ungrounded:WS-BOGUS-FIELD" in flags2

    # Static PIC width regex preserves full digit counts (e.g. PIC 9(5), PIC X(20)) & STRING sites
    from backend.stages.stage1_rules import format_static_pic_summary

    assert facts.data_items["WS-LUHN-SUM"].pic == "9(5)"
    assert facts.data_items["WS-LUHN-INPUT"].pic == "X(20)"
    pic_summary = format_static_pic_summary(facts, sources=valengn_sources)
    assert "WS-LUHN-SUM: PIC 9(5)" in pic_summary
    assert 'String.format("%05d"' in pic_summary


