import pytest

from eval.mutation import (
    MUTANTS_DIR,
    SAMPLES_DIR,
    _lf,
    apply_patch,
    intcalc_request,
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


def test_mutation_runs_use_the_shared_intcalc_loader_on_the_mutated_copy():
    import base64

    from backend.sandboxes.gnucobol.intcalc_driver import DRIVER_FILENAME, INPUT_FILENAME, SAMPLES_REL_INCLUDE

    case = load_cases(MUTANTS_DIR / "INTCALC" / "cases.json")[0]
    source = _lf(SAMPLES_DIR / "INTCALC.cbl")
    mutated = apply_patch(source, sorted((MUTANTS_DIR / "INTCALC").glob("M-*.patch"))[0].read_text(encoding="utf-8"))
    req = intcalc_request(mutated, case)
    assert req.entrypoint == DRIVER_FILENAME
    assert INPUT_FILENAME in req.workdir_files
    sent = base64.b64decode(req.workdir_files[f"{SAMPLES_REL_INCLUDE}/INTCALC.cbl"]).decode("utf-8")
    assert sent == mutated and "\r\n" not in sent
    assert _lf(SAMPLES_DIR / "INTCALC.cbl") == source  # pinned sample untouched

    case.inputs["accounts"][0]["ACCT-TYPE"] = "TOOLONG"
    with pytest.raises(ValueError, match="ACCT-TYPE"):
        intcalc_request(source, case)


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


def test_parse_pit_xml_detailed_breakdown():
    from eval.mutation import parse_pit_xml_detailed

    xml = (
        "<mutations>"
        "<mutation detected='true' status='KILLED'/>"
        "<mutation detected='false' status='SURVIVED'/>"
        "<mutation detected='false' status='NO_COVERAGE'/>"
        "<mutation detected='false' status='RUN_ERROR'/>"
        "</mutations>"
    )
    res = parse_pit_xml_detailed(xml)
    assert (res["killed"], res["survived"], res["no_coverage"], res["execution_errors"], res["tested"]) == (1, 1, 1, 1, 4)
    assert res["kill_rate"] == "0.2500"


def test_every_valengn_mutant_applies_to_temp_copy():
    from eval.mutation import valengn_request

    source = _lf(SAMPLES_DIR / "VALENGN.cbl")
    patches = sorted((MUTANTS_DIR / "VALENGN").glob("M-*.patch"))
    assert len(patches) == 10
    for patch in patches:
        mutated = apply_patch(source, patch.read_text(encoding="utf-8"), filename="VALENGN.cbl")
        assert mutated != source
    assert _lf(SAMPLES_DIR / "VALENGN.cbl") == source

    case = load_cases(MUTANTS_DIR / "VALENGN" / "cases.json")[0]
    req = valengn_request(mutated, case)
    assert req.entrypoint == "VALENGN_DRIVER.cbl"
