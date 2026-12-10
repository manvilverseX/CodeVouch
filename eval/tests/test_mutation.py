import pytest

from eval.mutation import (
    MUTANTS_DIR,
    SAMPLES_DIR,
    _lf,
    account_lines,
    apply_patch,
    load_cases,
    parse_pit_xml,
    run_cobol_mutation,
)


def test_every_committed_mutant_applies_to_a_copy():
    source = _lf(SAMPLES_DIR / "INTCALC.cbl")
    patches = sorted((MUTANTS_DIR / "INTCALC").glob("M-*.patch"))
    assert 10 <= len(patches) <= 20
    for patch in patches:
        assert apply_patch(source, patch.read_text(encoding="utf-8")) != source
    assert _lf(SAMPLES_DIR / "INTCALC.cbl") == source


def test_account_lines_are_fixed_width_and_reject_overflow():
    case = load_cases(MUTANTS_DIR / "INTCALC" / "cases.json")[0]
    assert {len(row) for row in account_lines(case).splitlines()} == {75}
    case.inputs["accounts"][0]["ACCT-TYPE"] = "TOOLONG"
    with pytest.raises(ValueError, match="ACCT-TYPE"):
        account_lines(case)


def test_kill_rate_counts_killed_survived_and_invalid(tmp_path, monkeypatch):
    import eval.mutation as m
    from backend.core.contracts import SandboxStatus

    results = {
        "a": (SandboxStatus.OK, "other", ""),
        "b": (SandboxStatus.OK, "same", ""),
        "c": (SandboxStatus.COMPILE_ERROR, "", ""),
    }
    monkeypatch.setattr(m, "apply_patch", lambda source, patch: patch)
    monkeypatch.setattr(m, "run_cobol_case", lambda client, source, case: results[source])
    patches = []
    for name in results:
        patches.append(tmp_path / f"{name}.patch")
        patches[-1].write_text(name, encoding="utf-8")
    case = load_cases(MUTANTS_DIR / "INTCALC" / "cases.json")[0]
    out = run_cobol_mutation(None, [case], patches, {case.case_id: "same"})
    assert (out["killed"], out["tested"], out["invalid"], out["kill_rate"]) == (1, 2, 1, "0.5000")


def test_parse_pit_xml():
    xml = "<mutations><mutation detected='true'/><mutation detected='false'/></mutations>"
    assert parse_pit_xml(xml) == {"killed": 1, "tested": 2, "kill_rate": "0.5000"}
