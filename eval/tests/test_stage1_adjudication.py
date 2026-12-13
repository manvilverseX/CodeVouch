"""Tests for Stage 1 C6 ground-truth rules and Precision/Recall adjudication."""

from __future__ import annotations

import json
from pathlib import Path

from eval.adjudicate_stage1 import (
    compute_pre_reconciliation_agreement,
    lines_overlap,
    score_stage1,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VALENGN_GT_PATH = REPO_ROOT / "eval" / "ground_truth" / "valengn_rules.json"


def test_valengn_ground_truth_schema_and_line_bounds() -> None:
    data = json.loads(VALENGN_GT_PATH.read_text(encoding="utf-8"))
    assert data["module"] == "VALENGN"
    rules = data["rules"]
    assert len(rules) >= 10

    valengn_lines = (REPO_ROOT / "samples" / "cobol-banking-masterclass" / "VALENGN.cbl").read_text(
        encoding="utf-8"
    ).splitlines()
    max_line = len(valengn_lines)
    valid_categories = {"rounding", "daycount", "validation", "tiering", "status", "io"}

    seen_ids: set[str] = set()
    for rule in rules:
        assert rule["rule_id"].startswith("GT-VALENGN-")
        assert rule["rule_id"] not in seen_ids
        seen_ids.add(rule["rule_id"])
        assert rule["module"] == "VALENGN"
        assert rule["category"] in valid_categories
        assert rule["statement"]
        assert "Suhas" in rule["labeled_by"]
        assert rule["lines"]
        for span in rule["lines"]:
            assert span["file"] == "VALENGN.cbl"
            assert 1 <= span["start"] <= span["end"] <= max_line


def test_c6_requires_both_line_overlap_and_semantic_equivalence() -> None:
    gt = [
        {"rule_id": "GT-VALENGN-001", "lines": [{"file": "VALENGN.cbl", "start": 10, "end": 20}]},
        {"rule_id": "GT-VALENGN-002", "lines": [{"file": "VALENGN.cbl", "start": 30, "end": 40}]},
    ]
    extracted = [
        {"rule_id": "R-VALENGN-001", "lines": [{"file": "VALENGN.cbl", "start": 15, "end": 25}]},
        {"rule_id": "R-VALENGN-002", "lines": [{"file": "VALENGN.cbl", "start": 50, "end": 60}]},
        {"rule_id": "R-VALENGN-003", "lines": [{"file": "VALENGN.cbl", "start": 32, "end": 35}]},
    ]
    adjudications = [
        {"extracted_rule_id": "R-VALENGN-001", "gt_rule_id": "GT-VALENGN-001", "semantic_equivalent": True},
        # Semantically marked equivalent, but lines do NOT overlap GT-VALENGN-002 -> rejected by C6!
        {"extracted_rule_id": "R-VALENGN-002", "gt_rule_id": "GT-VALENGN-002", "semantic_equivalent": True},
        # Lines overlap, but adjudicator marked semantic_equivalent=False -> FP
        {"extracted_rule_id": "R-VALENGN-003", "gt_rule_id": "GT-VALENGN-002", "semantic_equivalent": False},
    ]

    report = score_stage1(gt, extracted, adjudications)
    assert report["tp"] == 1
    assert report["fp"] == 2
    assert report["fn"] == 1
    assert report["precision"] == round(1 / 3, 4)
    assert report["recall"] == 0.5
    assert report["rejected_no_overlap"] == ["R-VALENGN-002->GT-VALENGN-002"]


def test_lines_overlap_and_pre_reconciliation_agreement() -> None:
    assert lines_overlap(
        [{"file": "samples/VALENGN.cbl", "start": 10, "end": 12}],
        [{"file": "VALENGN.cbl", "start": 12, "end": 15}],
    )
    assert not lines_overlap(
        [{"file": "VALENGN.cbl", "start": 10, "end": 12}],
        [{"file": "VALENGN.cbl", "start": 13, "end": 15}],
    )

    a = [
        {"lines": [{"file": "VALENGN.cbl", "start": 1, "end": 5}]},
        {"lines": [{"file": "VALENGN.cbl", "start": 10, "end": 15}]},
    ]
    b = [
        {"lines": [{"file": "VALENGN.cbl", "start": 3, "end": 6}]},
        {"lines": [{"file": "VALENGN.cbl", "start": 20, "end": 25}]},
    ]
    agr = compute_pre_reconciliation_agreement(a, b)
    assert agr["matched_a"] == 1
    assert agr["matched_b"] == 1
    assert agr["agreement"] == round(1 / 3, 4)


def test_intcalc_ground_truth_schema_and_line_bounds() -> None:
    gt_path = REPO_ROOT / "eval" / "ground_truth" / "intcalc_rules.json"
    data = json.loads(gt_path.read_text(encoding="utf-8"))
    assert data["module"] == "INTCALC"
    rules = data["rules"]
    assert len(rules) >= 12

    samples_dir = REPO_ROOT / "samples" / "cobol-banking-masterclass"
    line_counts = {
        fn: len((samples_dir / fn).read_text(encoding="utf-8").splitlines())
        for fn in ("INTCALC.cbl", "ACCTREC.cpy", "DATEUTIL.cpy")
    }
    valid_categories = {"rounding", "daycount", "validation", "tiering", "status", "io"}
    seen_ids: set[str] = set()
    for rule in rules:
        assert rule["rule_id"].startswith("GT-INTCALC-")
        assert rule["rule_id"] not in seen_ids
        seen_ids.add(rule["rule_id"])
        assert rule["module"] == "INTCALC"
        assert rule["category"] in valid_categories
        assert rule["statement"]
        assert rule["labeled_by"] == ["CodeVouch-Audit"]
        assert rule["agreed"] is False
        for span in rule["lines"]:
            assert span["file"] in line_counts
            assert 1 <= span["start"] <= span["end"] <= line_counts[span["file"]]


def test_blind_packets_exclude_annotator1_rules_and_include_sources() -> None:
    packets_dir = REPO_ROOT / "eval" / "ground_truth" / "packets"
    for mod, expected_file in (("VALENGN", "VALENGN.cbl"), ("INTCALC", "INTCALC.cbl")):
        md_text = (packets_dir / f"{mod}_annotator2_packet.md").read_text(encoding="utf-8")
        blank = json.loads((packets_dir / f"{mod}_annotator2_blank.json").read_text(encoding="utf-8"))
        gt_path = REPO_ROOT / "eval" / "ground_truth" / f"{mod.lower()}_rules.json"
        gt_rules = json.loads(gt_path.read_text(encoding="utf-8"))["rules"]

        assert expected_file in md_text
        assert "0001:" in md_text
        assert blank["independent_blind_submission"] is True
        assert blank["rules"][0]["agreed"] is False
        # Blind packet must never leak Annotator 1 rule IDs or statements
        for r in gt_rules:
            assert r["rule_id"] not in md_text
            assert r["statement"] not in md_text


def test_reconcile_rejects_synthetic_or_duplicate_annotators() -> None:
    import pytest
    from eval.adjudicate_stage1 import reconcile_ground_truth

    r1 = [{"rule_id": "GT-VALENGN-001", "statement": "s1", "lines": [{"file": "VALENGN.cbl", "start": 10, "end": 20}]}]
    r2 = [{"rule_id": "GT-VALENGN-A2-001", "statement": "s2", "lines": [{"file": "VALENGN.cbl", "start": 12, "end": 22}]}]

    with pytest.raises(ValueError, match="synthetic/AI"):
        reconcile_ground_truth(r1, r2, annotator1="Suhas", annotator2="Gemini")
    with pytest.raises(ValueError, match="distinct"):
        reconcile_ground_truth(r1, r2, annotator1="Suhas", annotator2="suhas")

    out = reconcile_ground_truth(
        r1,
        r2,
        annotator1="Suhas",
        annotator2="Swarna",
        agreed_pairs=[{"gt1_rule_id": "GT-VALENGN-001", "gt2_rule_id": "GT-VALENGN-A2-001", "agreed": True}],
    )
    assert out["pre_reconciliation_agreement"] == 1.0
    assert out["agreed_rule_count"] == 1
    assert out["rules"][0]["labeled_by"] == ["Suhas", "Swarna"]


def test_cli_score_fails_closed_when_gt_is_unagreed(tmp_path: Path) -> None:
    from eval.adjudicate_stage1 import main

    ext = tmp_path / "ext.json"
    adj = tmp_path / "adj.json"
    ext.write_text('{"rules": [{"rule_id": "R-VALENGN-001", "lines": [{"file": "VALENGN.cbl", "start": 154, "end": 160}]}]}', encoding="utf-8")
    adj.write_text('{"adjudications": [{"extracted_rule_id": "R-VALENGN-001", "gt_rule_id": "GT-VALENGN-001", "semantic_equivalent": true}]}', encoding="utf-8")

    # Unagreed GT must fail closed by default
    rc = main(["--gt", str(VALENGN_GT_PATH), "--extracted", str(ext), "--adjudications", str(adj)])
    assert rc == 2

    # Explicitly allowing provisional scoring succeeds and flags provisional_unagreed
    out_file = tmp_path / "score.json"
    rc2 = main(["--gt", str(VALENGN_GT_PATH), "--extracted", str(ext), "--adjudications", str(adj), "--allow-unagreed", "--out", str(out_file)])
    assert rc2 == 0
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["provisional_unagreed"] is True
    assert payload["tp"] == 1


