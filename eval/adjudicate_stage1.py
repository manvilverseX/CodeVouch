"""Stage 1 Business-Rule Extraction Precision/Recall adjudication (C6)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _load_rules(path: str | Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "rules" in data:
        return list(data["rules"])
    if isinstance(data, list):
        return data
    raise ValueError(f"Expected list or {{'rules': [...]}} in {path}")


def lines_overlap(spans_a: list[dict[str, Any]], spans_b: list[dict[str, Any]]) -> bool:
    """Return True if any 1-based line span in spans_a overlaps any span in spans_b."""
    for a in spans_a:
        file_a = Path(str(a["file"])).name
        start_a, end_a = int(a["start"]), int(a["end"])
        for b in spans_b:
            if Path(str(b["file"])).name != file_a:
                continue
            start_b, end_b = int(b["start"]), int(b["end"])
            if start_a <= end_b and start_b <= end_a:
                return True
    return False


def compute_pre_reconciliation_agreement(
    rules_a: list[dict[str, Any]],
    rules_b: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute line-overlap agreement between two independent annotator rule sets."""
    if not rules_a and not rules_b:
        return {"agreement": 1.0, "matched_a": 0, "matched_b": 0, "total_a": 0, "total_b": 0}

    matched_a: set[int] = set()
    matched_b: set[int] = set()
    for i, ra in enumerate(rules_a):
        for j, rb in enumerate(rules_b):
            if lines_overlap(ra.get("lines", []), rb.get("lines", [])):
                matched_a.add(i)
                matched_b.add(j)

    union_count = len(rules_a) + len(rules_b) - len(matched_a)
    agreement = len(matched_a) / union_count if union_count else 0.0
    return {
        "agreement": round(agreement, 4),
        "matched_a": len(matched_a),
        "matched_b": len(matched_b),
        "total_a": len(rules_a),
        "total_b": len(rules_b),
    }


def score_stage1(
    gt_rules: list[dict[str, Any]],
    extracted_rules: list[dict[str, Any]],
    adjudications: list[dict[str, Any]],
) -> dict[str, Any]:
    """Score extracted rules against C6 ground truth using line overlap + human adjudication."""
    gt_by_id = {r["rule_id"]: r for r in gt_rules}
    ext_by_id = {r["rule_id"]: r for r in extracted_rules}

    matched_ext_ids: set[str] = set()
    matched_gt_ids: set[str] = set()
    rejected_no_overlap: list[str] = []

    for adj in adjudications:
        if not adj.get("semantic_equivalent"):
            continue
        ext_id = adj["extracted_rule_id"]
        gt_id = adj["gt_rule_id"]
        ext_rule = ext_by_id.get(ext_id)
        gt_rule = gt_by_id.get(gt_id)
        if not ext_rule or not gt_rule:
            continue
        if lines_overlap(ext_rule.get("lines", []), gt_rule.get("lines", [])):
            matched_ext_ids.add(ext_id)
            matched_gt_ids.add(gt_id)
        else:
            rejected_no_overlap.append(f"{ext_id}->{gt_id}")

    tp = len(matched_ext_ids)
    fp = len(extracted_rules) - tp
    fn = len(gt_rules) - len(matched_gt_ids)
    precision = tp / len(extracted_rules) if extracted_rules else 0.0
    recall = len(matched_gt_ids) / len(gt_rules) if gt_rules else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "matched_extracted_ids": sorted(matched_ext_ids),
        "matched_gt_ids": sorted(matched_gt_ids),
        "missed_gt_ids": sorted(set(gt_by_id) - matched_gt_ids),
        "rejected_no_overlap": rejected_no_overlap,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 1 C6 Precision/Recall adjudication")
    parser.add_argument("--gt", required=True, help="Path to ground-truth JSON file")
    parser.add_argument("--extracted", required=True, help="Path to extracted rules JSON file")
    parser.add_argument("--adjudications", required=True, help="Path to human adjudication JSON file")
    parser.add_argument("--out", help="Optional path to write JSON summary")
    args = parser.parse_args(argv)

    gt_rules = _load_rules(args.gt)
    extracted_rules = _load_rules(args.extracted)
    adj_data = json.loads(Path(args.adjudications).read_text(encoding="utf-8"))
    adjudications = adj_data["adjudications"] if isinstance(adj_data, dict) else list(adj_data)

    report = score_stage1(gt_rules, extracted_rules, adjudications)
    rendered = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
