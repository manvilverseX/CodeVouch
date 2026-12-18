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


_SYNTHETIC_ANNOTATOR_MARKERS = (
    "gemini",
    "gpt",
    "claude",
    "llm",
    "ai",
    "bot",
    "synthetic",
    "model",
    "auto",
)

_MODULE_SPECS: dict[str, dict[str, Any]] = {
    "VALENGN": {
        "program_file": "VALENGN.cbl",
        "copybooks": ["ERRCODES.cpy"],
        "focus_note": (
            "Pure callable validation subprogram (VACT, VDAT, VAMT, LUHN, FULL). "
            "Check LINKAGE definitions, WS initialization defaults, INSPECT/IF checks, and COPYBOOK error codes."
        ),
    },
    "INTCALC": {
        "program_file": "INTCALC.cbl",
        "copybooks": ["ACCTREC.cpy", "DATEUTIL.cpy"],
        "focus_note": (
            "Batch interest calculator with ACT/360, ACT/365, 30/360, compound schedule loop, "
            "tiered savings/checking rules, FUNCTION CURRENT-DATE, COMP-3 ACCTMAST.DAT I/O, and INTEREST.RPT output. "
            "Inspect executable ROUNDED / COMPUTE statements directly and treat comments only as claims to verify."
        ),
    },
}


def _is_valid_human_annotator(name: str) -> bool:
    cleaned = name.strip()
    if len(cleaned) < 2:
        return False
    tokens = {tok for tok in cleaned.lower().replace("-", "_").split("_") if tok}
    if any(tok in _SYNTHETIC_ANNOTATOR_MARKERS for tok in tokens):
        return False
    return cleaned.lower() not in _SYNTHETIC_ANNOTATOR_MARKERS


def build_blind_annotator_packet(
    module: str,
    samples_dir: str | Path | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build a blind second-annotator packet and blank JSON template with zero Annotator-1 rules."""
    mod = module.strip().upper()
    if mod not in _MODULE_SPECS:
        raise ValueError(f"Unsupported module for annotator packet: {module}")
    spec = _MODULE_SPECS[mod]
    repo_root = Path(__file__).resolve().parents[1]
    base_dir = Path(samples_dir) if samples_dir is not None else repo_root / "samples" / "cobol-banking-masterclass"

    files_to_include = [spec["program_file"], *spec["copybooks"]]
    md_lines: list[str] = [
        f"# CodeVouch C6 Blind Second-Annotator Packet — `{mod}`",
        "",
        "## Purpose & Blindness Rules",
        "- This packet is prepared for an **independent second human engineer** per Contract **C6**.",
        "- Annotator 1's extracted rules, line spans, and notes are **intentionally excluded** so your labels remain independent.",
        "- Do **not** use AI/LLM tools, synthetic identities, or copy another annotator's file.",
        "- **Authoritative Source Rule:** Label only what **executable COBOL statements** do. Treat COBOL comments strictly as claims to verify against executable code (note any comment-vs-code contradictions).",
        f"- **Module Focus:** {spec['focus_note']}",
        "",
        "## Output Schema & Instructions",
        f"Fill out `{mod}_annotator2_blank.json` (save under a new filename such as `eval/ground_truth/{mod.lower()}_annotator2.json`) and supply your real name in `annotator` and each rule's `labeled_by` list (`[\"<Your Name>\"]`). Leave `agreed: false` until reconciliation.",
        "",
        "Required fields per rule:",
        "- `rule_id`: Provisional ID such as `GT-" + mod + "-A2-001` (reconciled later)",
        f"- `module`: `\"{mod}\"`",
        "- `statement`: Concise description of the executable business rule",
        "- `lines`: Non-empty list of 1-based physical spans `[{\"file\": \"<filename>\", \"start\": <int>, \"end\": <int>}]`",
        "- `category`: One of `rounding | daycount | validation | tiering | status | io`",
        "- `labeled_by`: `[\"<Your Name>\"]`",
        "- `agreed`: `false`",
        "- `notes`: Optional observations (e.g., comment-vs-code contradictions, WORKING-STORAGE defaults)",
        "",
        "## Complete Numbered Source & Copybooks (1-Based Physical Lines)",
        "",
    ]

    file_manifests: list[dict[str, Any]] = []
    for fname in files_to_include:
        fpath = base_dir / fname
        if not fpath.is_file():
            raise FileNotFoundError(f"Required COBOL source not found: {fpath}")
        src_lines = fpath.read_text(encoding="utf-8").splitlines()
        file_manifests.append({"file": fname, "line_count": len(src_lines)})
        md_lines.append(f"### `{fname}` (`1`–`{len(src_lines)}`)")
        md_lines.append("```cobol")
        for idx, text in enumerate(src_lines, 1):
            md_lines.append(f"{idx:04d}: {text}")
        md_lines.append("```")
        md_lines.append("")

    blank_template: dict[str, Any] = {
        "module": mod,
        "annotator": "<REPLACE_WITH_SECOND_HUMAN_NAME>",
        "independent_blind_submission": True,
        "source_files": file_manifests,
        "categories": ["rounding", "daycount", "validation", "tiering", "status", "io"],
        "rules": [
            {
                "rule_id": f"GT-{mod}-A2-001",
                "module": mod,
                "statement": "<Describe executable rule #1 from source lines>",
                "lines": [{"file": spec["program_file"], "start": 1, "end": 1}],
                "category": "validation" if mod == "VALENGN" else "rounding",
                "labeled_by": ["<REPLACE_WITH_SECOND_HUMAN_NAME>"],
                "agreed": False,
                "notes": "",
            }
        ],
    }
    return "\n".join(md_lines) + "\n", blank_template


def suggest_reconciliation_pairs(
    gt1_rules: list[dict[str, Any]],
    gt2_rules: list[dict[str, Any]],
    *,
    annotator1: str,
    annotator2: str,
) -> dict[str, Any]:
    """Suggest overlapping rule pairs and list unmatched solo rules for human review (never marks agreed)."""
    a1 = annotator1.strip()
    a2 = annotator2.strip()
    if not _is_valid_human_annotator(a1) or not _is_valid_human_annotator(a2):
        raise ValueError("C6 requires two genuine human annotator names (synthetic/AI names rejected).")
    if a1.lower() == a2.lower():
        raise ValueError("C6 requires two distinct independent human annotators.")

    suggested_pairs: list[dict[str, Any]] = []
    used_gt1: set[str] = set()
    used_gt2: set[str] = set()
    for r1 in gt1_rules:
        for r2 in gt2_rules:
            if r2["rule_id"] in used_gt2:
                continue
            if lines_overlap(r1.get("lines", []), r2.get("lines", [])):
                used_gt1.add(r1["rule_id"])
                used_gt2.add(r2["rule_id"])
                suggested_pairs.append(
                    {
                        "gt1_rule_id": r1["rule_id"],
                        "gt2_rule_id": r2["rule_id"],
                        "gt1_statement": r1.get("statement", ""),
                        "gt2_statement": r2.get("statement", ""),
                        "lines": r1.get("lines", []),
                        "agreed": None,
                        "reconciled_statement": None,
                    }
                )
                break

    unmatched_gt1 = [
        {"rule_id": r["rule_id"], "statement": r.get("statement", ""), "category": r.get("category", ""), "lines": r.get("lines", [])}
        for r in gt1_rules
        if r["rule_id"] not in used_gt1
    ]
    unmatched_gt2 = [
        {"rule_id": r["rule_id"], "statement": r.get("statement", ""), "category": r.get("category", ""), "lines": r.get("lines", [])}
        for r in gt2_rules
        if r["rule_id"] not in used_gt2
    ]
    return {
        "annotators": [a1, a2],
        "suggested_pairs": suggested_pairs,
        "unmatched_gt1": unmatched_gt1,
        "unmatched_gt2": unmatched_gt2,
        "instructions": "Humans must inspect each suggested pair and every unmatched rule, set agreed to true/false, then re-run with --pairs.",
    }


def reconcile_ground_truth(
    gt1_rules: list[dict[str, Any]],
    gt2_rules: list[dict[str, Any]],
    *,
    annotator1: str,
    annotator2: str,
    agreed_pairs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a C6-compliant dual-human GT dataset strictly from human --pairs decisions."""
    a1 = annotator1.strip()
    a2 = annotator2.strip()
    if not _is_valid_human_annotator(a1) or not _is_valid_human_annotator(a2):
        raise ValueError("C6 requires two genuine human annotator names (synthetic/AI names rejected).")
    if a1.lower() == a2.lower():
        raise ValueError("C6 requires two distinct independent human annotators.")

    pre_agreement = compute_pre_reconciliation_agreement(gt1_rules, gt2_rules)
    gt1_by_id = {r["rule_id"]: r for r in gt1_rules}
    gt2_by_id = {r["rule_id"]: r for r in gt2_rules}

    if agreed_pairs is None:
        raise ValueError("Human reconciliation requires explicit --pairs decisions; automatic agreement is forbidden.")

    reconciled_rules: list[dict[str, Any]] = []
    covered_gt1: set[str] = set()
    covered_gt2: set[str] = set()
    solo_rules: list[dict[str, Any]] = []

    for pair in agreed_pairs:
        if not isinstance(pair.get("agreed"), bool):
            raise ValueError(f"Unfinished reconciliation decision (agreed must be boolean true/false): {pair}")
        r1_id = pair.get("gt1_rule_id")
        r2_id = pair.get("gt2_rule_id")
        if r1_id is None and r2_id is None:
            raise ValueError(f"Reconciliation entry must name at least one rule: {pair}")
        if r1_id is not None and r1_id not in gt1_by_id:
            raise ValueError(f"Unknown gt1_rule_id in reconciliation pair: {pair}")
        if r2_id is not None and r2_id not in gt2_by_id:
            raise ValueError(f"Unknown gt2_rule_id in reconciliation pair: {pair}")
        if r1_id is not None:
            covered_gt1.add(r1_id)
        if r2_id is not None:
            covered_gt2.add(r2_id)

        base = dict(gt1_by_id[r1_id] if r1_id is not None else gt2_by_id[r2_id])
        base["statement"] = pair.get("reconciled_statement") or base["statement"]
        base["lines"] = pair.get("reconciled_lines") or base["lines"]
        base["labeled_by"] = [a1, a2]
        base["agreed"] = bool(pair["agreed"])
        if r1_id is None or r2_id is None:
            solo_rules.append({"rule_id": base["rule_id"], "source": "gt1" if r1_id is not None else "gt2", "agreed": base["agreed"]})
        reconciled_rules.append(base)

    missing_gt1 = sorted(set(gt1_by_id) - covered_gt1)
    missing_gt2 = sorted(set(gt2_by_id) - covered_gt2)
    if missing_gt1 or missing_gt2:
        raise ValueError(
            f"Incomplete reconciliation: uncovered gt1={missing_gt1}, uncovered gt2={missing_gt2}. Every rule needs a human decision."
        )

    return {
        "pre_reconciliation_agreement": pre_agreement["agreement"],
        "agreement_details": pre_agreement,
        "annotators": [a1, a2],
        "agreed_rule_count": sum(1 for r in reconciled_rules if r.get("agreed")),
        "solo_rules": solo_rules,
        "rules": reconciled_rules,
    }


def validate_ground_truth_for_c6(gt_rules: list[dict[str, Any]]) -> list[str]:
    """Return reasons why gt_rules does not yet satisfy full C6 dual-human agreed status."""
    issues: list[str] = []
    if not gt_rules:
        return ["Ground-truth rule list is empty."]
    for rule in gt_rules:
        rid = rule.get("rule_id", "<unknown>")
        labelers = [str(x).strip() for x in rule.get("labeled_by", []) if str(x).strip()]
        distinct_humans = {x.lower() for x in labelers if _is_valid_human_annotator(x)}
        if len(distinct_humans) < 2:
            issues.append(f"{rid}: requires >= 2 distinct human labelers (found {labelers}).")
        if rule.get("agreed") is not True:
            issues.append(f"{rid}: agreed is not True.")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 1 C6 Precision/Recall adjudication & packet builder")
    parser.add_argument("--prepare-packet", choices=["VALENGN", "INTCALC"], help="Generate blind 2nd-annotator packet")
    parser.add_argument("--packet-dir", help="Directory to write generated blind packet & blank template")
    parser.add_argument("--reconcile", action="store_true", help="Reconcile GT1 + GT2 human submissions")
    parser.add_argument("--gt1", help="Path to Annotator 1 ground-truth JSON")
    parser.add_argument("--gt2", help="Path to Annotator 2 ground-truth JSON")
    parser.add_argument("--pairs", help="Optional reconciliation pairs JSON")
    parser.add_argument("--gt", help="Path to agreed ground-truth JSON file (score mode)")
    parser.add_argument("--extracted", help="Path to extracted rules JSON file (score mode)")
    parser.add_argument("--adjudications", help="Path to human adjudication JSON file (score mode)")
    parser.add_argument("--allow-unagreed", action="store_true", help="Allow provisional scoring when C6 dual-human agreement is incomplete")
    parser.add_argument("--out", help="Optional path to write JSON summary")
    args = parser.parse_args(argv)

    if args.prepare_packet:
        md_text, blank_json = build_blind_annotator_packet(args.prepare_packet)
        if args.packet_dir:
            pdir = Path(args.packet_dir)
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / f"{args.prepare_packet}_annotator2_packet.md").write_text(md_text, encoding="utf-8")
            (pdir / f"{args.prepare_packet}_annotator2_blank.json").write_text(
                json.dumps(blank_json, indent=2) + "\n", encoding="utf-8"
            )
        else:
            print(md_text[:1200])
        return 0

    if args.reconcile:
        if not args.gt1 or not args.gt2:
            parser.error("--reconcile requires --gt1 and --gt2")
        d1 = json.loads(Path(args.gt1).read_text(encoding="utf-8"))
        d2 = json.loads(Path(args.gt2).read_text(encoding="utf-8"))
        r1 = d1["rules"] if isinstance(d1, dict) else list(d1)
        r2 = d2["rules"] if isinstance(d2, dict) else list(d2)
        a1 = str((r1[0].get("labeled_by") or [""])[0]) if r1 else ""
        a2 = str(d2.get("annotator") or ((r2[0].get("labeled_by") or [""])[0] if r2 else ""))

        if not args.pairs:
            if args.out and Path(args.out).exists():
                print(json.dumps({"error": "FILE_EXISTS", "message": f"Refusing to overwrite existing pairs file: {args.out}"}))
                return 2
            suggestion = suggest_reconciliation_pairs(r1, r2, annotator1=a1, annotator2=a2)
            rendered = json.dumps(suggestion, indent=2)
            if args.out:
                Path(args.out).write_text(rendered + "\n", encoding="utf-8")
                print(f"Wrote suggested pairs to {args.out}. Humans must set agreed: true/false on each pair and unmatched rule, then re-run with --pairs {args.out}.")
            else:
                print(rendered)
            return 0

        pairs_raw = json.loads(Path(args.pairs).read_text(encoding="utf-8"))
        pairs = pairs_raw["suggested_pairs"] if isinstance(pairs_raw, dict) else list(pairs_raw)
        try:
            result = reconcile_ground_truth(r1, r2, annotator1=a1, annotator2=a2, agreed_pairs=pairs)
        except ValueError as exc:
            print(json.dumps({"error": "INCOMPLETE_RECONCILIATION", "message": str(exc)}))
            return 2
        rendered = json.dumps(result, indent=2)
        if args.out:
            Path(args.out).write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0

    if not args.gt or not args.extracted or not args.adjudications:
        parser.error("Score mode requires --gt, --extracted, and --adjudications")

    gt_rules = _load_rules(args.gt)
    c6_issues = validate_ground_truth_for_c6(gt_rules)
    if c6_issues and not args.allow_unagreed:
        print(json.dumps({"error": "C6_GROUND_TRUTH_INCOMPLETE", "issues": c6_issues[:5]}, indent=2))
        return 2

    extracted_rules = _load_rules(args.extracted)
    adj_data = json.loads(Path(args.adjudications).read_text(encoding="utf-8"))
    adjudications = adj_data["adjudications"] if isinstance(adj_data, dict) else list(adj_data)

    report = score_stage1(gt_rules, extracted_rules, adjudications)
    report["provisional_unagreed"] = bool(c6_issues)
    rendered = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
