"""Focused tests for C15 deterministic Repair vs Held-Out split and code-level guard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.core.contracts import CanonicalFixture, FixtureOrigin, FixtureSplit
from backend.sandboxes.fixture_split import (
    SplitGuardError,
    assert_no_heldout_prompt_leakage,
    build_split_manifest,
    enforce_repair_split_guard,
    generate_intcalc_boundary_fixtures,
    load_split_manifest,
    save_split_manifest,
)


def _sample_fixtures() -> list[CanonicalFixture]:
    return generate_intcalc_boundary_fixtures()


def test_deterministic_split_no_overlap_complete_and_stable() -> None:
    fixtures = _sample_fixtures()
    m1 = build_split_manifest(module="INTCALC", fixtures=fixtures, seed="codevouch-phase3-v1")
    m2 = build_split_manifest(module="INTCALC", fixtures=fixtures, seed="codevouch-phase3-v1")

    assert m1.model_dump() == m2.model_dump()
    repair_set = set(m1.repair_case_ids)
    heldout_set = set(m1.heldout_case_ids)
    all_ids = {fx.case_id for fx in fixtures}

    assert repair_set.isdisjoint(heldout_set)
    assert (repair_set | heldout_set) == all_ids
    assert len(repair_set) > 0
    assert len(heldout_set) > 0


def test_c15_guard_blocks_heldout_and_accepts_repair(tmp_path: Path) -> None:
    fixtures = _sample_fixtures()
    manifest = build_split_manifest(module="INTCALC", fixtures=fixtures, seed="codevouch-phase3-v1")
    split_path = tmp_path / "split.json"
    save_split_manifest(manifest, split_path)

    repair_fixtures = [
        fx.model_copy(update={"split": FixtureSplit.REPAIR})
        for fx in fixtures
        if fx.case_id in set(manifest.repair_case_ids)
    ]
    heldout_fixtures = [
        fx.model_copy(update={"split": FixtureSplit.HELDOUT})
        for fx in fixtures
        if fx.case_id in set(manifest.heldout_case_ids)
    ]

    # Repair fixtures pass C15 guard
    checked = enforce_repair_split_guard(repair_fixtures, split_path=split_path)
    assert [fx.case_id for fx in checked] == [fx.case_id for fx in repair_fixtures]

    # Held-out fixture rejected even if caller spoofs split="repair" in memory
    spoofed = heldout_fixtures[0].model_copy(update={"split": FixtureSplit.REPAIR})
    with pytest.raises(SplitGuardError, match="C15"):
        enforce_repair_split_guard([spoofed], split_path=split_path)

    # Unknown case ID not in repair manifest fails closed
    unknown = repair_fixtures[0].model_copy(update={"case_id": "INTCALC-UNKNOWN-999"})
    with pytest.raises(SplitGuardError, match="not registered"):
        enforce_repair_split_guard([unknown], split_path=split_path)


def test_c15_guard_fails_closed_on_missing_malformed_duplicate_and_tampered(tmp_path: Path) -> None:
    fixtures = _sample_fixtures()
    manifest = build_split_manifest(module="INTCALC", fixtures=fixtures, seed="codevouch-phase3-v1")

    # Missing split.json
    missing_path = tmp_path / "missing_split.json"
    with pytest.raises(SplitGuardError, match="Missing"):
        load_split_manifest(missing_path)

    # Malformed JSON
    malformed_path = tmp_path / "malformed.json"
    malformed_path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(SplitGuardError, match="Malformed"):
        load_split_manifest(malformed_path)

    # Tampered split.json (moving heldout ID into repair without updating integrity hash)
    tampered_path = tmp_path / "tampered.json"
    save_split_manifest(manifest, tampered_path)
    raw = json.loads(tampered_path.read_text(encoding="utf-8"))
    moved_id = raw["heldout_case_ids"].pop(0)
    raw["repair_case_ids"].append(moved_id)
    tampered_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    with pytest.raises(SplitGuardError, match="integrity"):
        load_split_manifest(tampered_path)

    # Duplicate case IDs rejected at split generation & load
    dup_fixtures = [fixtures[0], fixtures[0]]
    with pytest.raises(SplitGuardError, match="Duplicate"):
        build_split_manifest(module="INTCALC", fixtures=dup_fixtures, seed="s")

    dup_json = tmp_path / "dup.json"
    raw_dup = manifest.model_dump(mode="json")
    raw_dup["repair_case_ids"].append(raw_dup["repair_case_ids"][0])
    dup_json.write_text(json.dumps(raw_dup), encoding="utf-8")
    with pytest.raises(SplitGuardError, match="Duplicate"):
        load_split_manifest(dup_json)


def test_c15_prompt_leakage_guard() -> None:
    fixtures = _sample_fixtures()
    manifest = build_split_manifest(module="INTCALC", fixtures=fixtures, seed="codevouch-phase3-v1")
    heldout_fx = next(fx for fx in fixtures if fx.case_id in set(manifest.heldout_case_ids))

    clean_prompt = "Translate INTCALC.cbl using repair case INTCALC-R4-001 and test T-INTCALC-0004."
    assert_no_heldout_prompt_leakage(
        clean_prompt.replace("INTCALC-0004", "XXXX")
        if heldout_fx.case_id == "INTCALC-R4-002"
        else clean_prompt,
        manifest=manifest,
        heldout_expected_outputs={heldout_fx.case_id: "SECRET_HELDOUT_LINE_999"},
    )
    # Specifically verify T-<MODULE>-0004 test ID never false-positives on <MODULE>-0004
    t_manifest = load_split_manifest(Path(__file__).resolve().parents[2] / "fixtures" / "INTCALC" / "split.json")
    assert_no_heldout_prompt_leakage("Mismatch [T-INTCALC-0004/INTCALC-0006]", manifest=t_manifest)
    with pytest.raises(SplitGuardError, match="Held-out leakage"):
        assert_no_heldout_prompt_leakage("Mismatch INTCALC-0004 failed", manifest=t_manifest)

    with pytest.raises(SplitGuardError, match="Held-out leakage"):
        assert_no_heldout_prompt_leakage(
            f"Check case {heldout_fx.case_id}",
            manifest=manifest,
        )

    with pytest.raises(SplitGuardError, match="Held-out expected output"):
        assert_no_heldout_prompt_leakage(
            "Expected report contains SECRET_HELDOUT_LINE_999",
            manifest=manifest,
            heldout_expected_outputs={heldout_fx.case_id: "SECRET_HELDOUT_LINE_999"},
        )


def test_committed_valengn_and_intcalc_splits_are_valid() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for mod in ("VALENGN", "INTCALC"):
        split_path = repo_root / "fixtures" / mod / "split.json"
        assert split_path.is_file(), f"Missing frozen split manifest at {split_path}"
        manifest = load_split_manifest(split_path)
        assert manifest.module == mod
        assert set(manifest.repair_case_ids).isdisjoint(set(manifest.heldout_case_ids))
        case_files = sorted((repo_root / "fixtures" / mod).glob("*/case.json"))
        disk_ids = {json.loads(p.read_text(encoding="utf-8"))["case_id"] for p in case_files}
        assert disk_ids == (set(manifest.repair_case_ids) | set(manifest.heldout_case_ids))
