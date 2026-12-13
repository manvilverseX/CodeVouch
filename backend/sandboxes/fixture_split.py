"""C15 deterministic Repair vs Held-Out dataset split, PIC boundary generator, and code-level guard."""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Mapping, Sequence

from pydantic import Field, ValidationError

from backend.core.contracts import (
    CanonicalFixture,
    ContractModel,
    FixtureOrigin,
    FixtureSplit,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURES_DIR = REPO_ROOT / "fixtures"
DEFAULT_SPLIT_SEED = "codevouch-phase3-v1"


class SplitGuardError(ValueError):
    """Fail-closed C15 error raised on held-out leakage, missing, malformed, or tampered split metadata."""


class SplitManifest(ContractModel):
    """Frozen deterministic Repair vs Held-Out split manifest (fixtures/<MODULE>/split.json)."""

    module: str
    seed: str
    algorithm: str = "sha256-hash-partition-v1"
    heldout_ratio: str = "0.30"
    total_cases: int = Field(..., ge=1)
    repair_case_ids: list[str] = Field(default_factory=list)
    heldout_case_ids: list[str] = Field(default_factory=list)
    integrity_sha256: str


def compute_split_integrity_hash(
    *,
    module: str,
    seed: str,
    algorithm: str,
    heldout_ratio: str,
    repair_case_ids: Sequence[str],
    heldout_case_ids: Sequence[str],
) -> str:
    """Compute canonical SHA-256 digest over frozen split assignments."""
    payload = {
        "algorithm": algorithm,
        "heldout_case_ids": list(heldout_case_ids),
        "heldout_ratio": heldout_ratio,
        "module": module.upper(),
        "repair_case_ids": list(repair_case_ids),
        "seed": seed,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_manifest_invariants(manifest: SplitManifest) -> None:
    if len(manifest.repair_case_ids) != len(set(manifest.repair_case_ids)):
        raise SplitGuardError("Duplicate case_id found in repair_case_ids.")
    if len(manifest.heldout_case_ids) != len(set(manifest.heldout_case_ids)):
        raise SplitGuardError("Duplicate case_id found in heldout_case_ids.")

    repair_set = set(manifest.repair_case_ids)
    heldout_set = set(manifest.heldout_case_ids)
    overlap = repair_set & heldout_set
    if overlap:
        raise SplitGuardError(f"C15 violation: overlap between repair and heldout sets: {sorted(overlap)}")

    if len(repair_set) + len(heldout_set) != manifest.total_cases:
        raise SplitGuardError(
            f"Split count mismatch: total_cases={manifest.total_cases} != {len(repair_set) + len(heldout_set)}"
        )

    expected_hash = compute_split_integrity_hash(
        module=manifest.module,
        seed=manifest.seed,
        algorithm=manifest.algorithm,
        heldout_ratio=manifest.heldout_ratio,
        repair_case_ids=manifest.repair_case_ids,
        heldout_case_ids=manifest.heldout_case_ids,
    )
    if manifest.integrity_sha256 != expected_hash:
        raise SplitGuardError(
            f"Split manifest integrity check failed for {manifest.module}: "
            f"expected {expected_hash}, got {manifest.integrity_sha256}"
        )


def build_split_manifest(
    *,
    module: str,
    fixtures: Sequence[CanonicalFixture],
    seed: str = DEFAULT_SPLIT_SEED,
    heldout_ratio: Decimal = Decimal("0.30"),
    respect_existing_splits: bool = False,
) -> SplitManifest:
    """Create a deterministic, non-overlapping Repair vs Held-Out split manifest."""
    if not fixtures:
        raise SplitGuardError("Cannot build split manifest from empty fixtures list.")

    module_upper = module.strip().upper()
    seen: set[str] = set()
    for fx in fixtures:
        if fx.module.upper() != module_upper:
            raise SplitGuardError(f"Fixture {fx.case_id} belongs to {fx.module}, expected {module_upper}")
        if fx.case_id in seen:
            raise SplitGuardError(f"Duplicate case_id in fixtures: {fx.case_id}")
        seen.add(fx.case_id)

    ratio_str = str(heldout_ratio)
    if respect_existing_splits:
        repair_ids = sorted(fx.case_id for fx in fixtures if fx.split == FixtureSplit.REPAIR)
        heldout_ids = sorted(fx.case_id for fx in fixtures if fx.split == FixtureSplit.HELDOUT)
        algorithm = "frozen-existing-fixture-split-v1"
    else:
        scored: list[tuple[int, str]] = []
        for fx in fixtures:
            digest = hashlib.sha256(f"{seed}:{module_upper}:{fx.case_id}".encode("utf-8")).hexdigest()
            scored.append((int(digest[:16], 16), fx.case_id))
        scored.sort()

        total = len(scored)
        heldout_count = max(1, int((Decimal(total) * heldout_ratio).to_integral_value()))
        if total > 1 and heldout_count >= total:
            heldout_count = total - 1

        heldout_ids = sorted(cid for _, cid in scored[:heldout_count])
        repair_ids = sorted(cid for _, cid in scored[heldout_count:])
        algorithm = "sha256-hash-partition-v1"

    integrity = compute_split_integrity_hash(
        module=module_upper,
        seed=seed,
        algorithm=algorithm,
        heldout_ratio=ratio_str,
        repair_case_ids=repair_ids,
        heldout_case_ids=heldout_ids,
    )
    manifest = SplitManifest(
        module=module_upper,
        seed=seed,
        algorithm=algorithm,
        heldout_ratio=ratio_str,
        total_cases=len(fixtures),
        repair_case_ids=repair_ids,
        heldout_case_ids=heldout_ids,
        integrity_sha256=integrity,
    )
    _validate_manifest_invariants(manifest)
    return manifest


def save_split_manifest(manifest: SplitManifest, path: Path) -> None:
    """Validate invariants and write split.json atomically."""
    _validate_manifest_invariants(manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")


def load_split_manifest(path: Path) -> SplitManifest:
    """Load and fail-closed verify fixtures/<MODULE>/split.json."""
    if not path.is_file():
        raise SplitGuardError(f"Missing C15 split manifest: {path}")
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SplitGuardError(f"Malformed JSON in C15 split manifest {path}: {exc}") from exc

    if isinstance(data, dict):
        r_ids = data.get("repair_case_ids", [])
        h_ids = data.get("heldout_case_ids", [])
        if isinstance(r_ids, list) and len(r_ids) != len(set(r_ids)):
            raise SplitGuardError(f"Duplicate case_id found in repair_case_ids in {path}")
        if isinstance(h_ids, list) and len(h_ids) != len(set(h_ids)):
            raise SplitGuardError(f"Duplicate case_id found in heldout_case_ids in {path}")

    try:
        manifest = SplitManifest.model_validate(data)
    except ValidationError as exc:
        raise SplitGuardError(f"Invalid C15 split manifest schema in {path}: {exc}") from exc

    _validate_manifest_invariants(manifest)
    return manifest


def enforce_repair_split_guard(
    fixtures: Sequence[CanonicalFixture],
    *,
    split_path: Path | None = None,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    split_manifest: SplitManifest | None = None,
) -> list[CanonicalFixture]:
    """Fail-closed C15 guard blocking held-out, spoofed, or unregistered fixtures from repair."""
    if not fixtures:
        raise SplitGuardError("C15 guard requires at least one repair fixture.")

    module_upper = fixtures[0].module.upper()
    if split_manifest is not None:
        _validate_manifest_invariants(split_manifest)
        manifest = split_manifest
        resolved_path = Path(f"<generated:{module_upper}>")
    else:
        resolved_path = split_path or (fixtures_dir / module_upper / "split.json")
        manifest = load_split_manifest(resolved_path)
    if manifest.module.upper() != module_upper:
        raise SplitGuardError(
            f"C15 module mismatch: fixture module {module_upper} != manifest {manifest.module}"
        )

    repair_set = set(manifest.repair_case_ids)
    heldout_set = set(manifest.heldout_case_ids)
    seen: set[str] = set()

    for fx in fixtures:
        if fx.module.upper() != module_upper:
            raise SplitGuardError(f"C15 mixed module in repair batch: {fx.case_id} ({fx.module})")
        if fx.case_id in seen:
            raise SplitGuardError(f"Duplicate case_id {fx.case_id} passed to repair.")
        seen.add(fx.case_id)

        if fx.case_id in heldout_set or fx.split != FixtureSplit.REPAIR:
            raise SplitGuardError(
                f"C15 violation: held-out fixture {fx.case_id!r} is forbidden in repair workflows."
            )
        if fx.case_id not in repair_set:
            raise SplitGuardError(
                f"C15 violation: case_id {fx.case_id!r} is not registered in frozen repair split {resolved_path}."
            )

    return list(fixtures)


def assert_no_heldout_prompt_leakage(
    text_payload: str,
    *,
    manifest: SplitManifest,
    heldout_expected_outputs: Mapping[str, str] | None = None,
) -> None:
    """Verify repair/candidate prompts contain zero held-out case IDs or held-out expected outputs."""
    for heldout_id in manifest.heldout_case_ids:
        if not heldout_id:
            continue
        pattern = rf"(?<![A-Z0-9_-]){re.escape(heldout_id)}(?![A-Z0-9_-])"
        if re.search(pattern, text_payload):
            raise SplitGuardError(
                f"Held-out leakage detected: held-out case_id {heldout_id!r} appeared in prompt payload."
            )
    if heldout_expected_outputs:
        for cid, expected in heldout_expected_outputs.items():
            snippet = expected.strip()
            if snippet and snippet in text_payload:
                raise SplitGuardError(
                    f"Held-out expected output leakage detected for {cid!r} in prompt payload."
                )


def generate_intcalc_boundary_fixtures(
    seed: str = DEFAULT_SPLIT_SEED,
) -> list[CanonicalFixture]:
    """Generate deterministic PIC boundary & day-count canonical C2 fixtures for INTCALC.cbl."""
    raw_specs: list[tuple[str, str, FixtureOrigin, list[dict[str, str]]]] = [
        (
            "INTCALC-0001",
            "20260329",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000001",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "10000.00",
                    "ACCT-INTEREST-RATE": "0.020000",
                    "ACCT-OPEN-DATE": "20240229",
                    "ACCT-LAST-STMT-DATE": "20260228",
                }
            ],
        ),
        (
            "INTCALC-0002",
            "20260301",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000002",
                    "ACCT-TYPE": "MM",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "250000.00",
                    "ACCT-INTEREST-RATE": "0.048500",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260131",
                }
            ],
        ),
        (
            "INTCALC-0003",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000003",
                    "ACCT-TYPE": "LN",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "180000.00",
                    "ACCT-INTEREST-RATE": "0.067500",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260131",
                }
            ],
        ),
        (
            "INTCALC-0004",
            "20260310",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000004",
                    "ACCT-TYPE": "LN",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "100.00",
                    "ACCT-INTEREST-RATE": "0.018000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260309",
                },
                {
                    "ACCT-NUMBER": "BNKA000100000005",
                    "ACCT-TYPE": "LN",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "500.00",
                    "ACCT-INTEREST-RATE": "0.018000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260309",
                },
            ],
        ),
        (
            "INTCALC-0005",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000006",
                    "ACCT-TYPE": "CH",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "0.00",
                    "ACCT-INTEREST-RATE": "0.040000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260101",
                },
                {
                    "ACCT-NUMBER": "BNKA000100000007",
                    "ACCT-TYPE": "CH",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "-250.00",
                    "ACCT-INTEREST-RATE": "0.040000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260101",
                },
            ],
        ),
        (
            "INTCALC-0006",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000008",
                    "ACCT-TYPE": "CD",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "9999999999.99",
                    "ACCT-INTEREST-RATE": "0.052500",
                    "ACCT-OPEN-DATE": "20240229",
                    "ACCT-LAST-STMT-DATE": "20260228",
                }
            ],
        ),
        (
            "INTCALC-0007",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000009",
                    "ACCT-TYPE": "MG",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "420000.99",
                    "ACCT-INTEREST-RATE": "0.061250",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260130",
                }
            ],
        ),
        (
            "INTCALC-0008",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000010",
                    "ACCT-TYPE": "CC",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "1500.00",
                    "ACCT-INTEREST-RATE": "0.219900",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260301",
                }
            ],
        ),
        (
            "INTCALC-0009",
            "20260331",
            FixtureOrigin.BOUNDARY,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000011",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "C",
                    "ACCT-CURRENT-BAL": "5000.00",
                    "ACCT-INTEREST-RATE": "0.020000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260228",
                },
                {
                    "ACCT-NUMBER": "BNKA000100000012",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "5000.00",
                    "ACCT-INTEREST-RATE": "0.000000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260228",
                },
            ],
        ),
        (
            "INTCALC-0010",
            "20260302",
            FixtureOrigin.MANUAL,
            [
                {
                    "ACCT-NUMBER": "BNKA000100000013",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "10000.00",
                    "ACCT-INTEREST-RATE": "0.040000",
                    "ACCT-OPEN-DATE": "20260101",
                    "ACCT-LAST-STMT-DATE": "00000000",
                }
            ],
        ),
    ]

    temp_fixtures = [
        CanonicalFixture(
            case_id=cid,
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date=as_of,
            origin=origin,
            inputs={"accounts": accounts},
        )
        for cid, as_of, origin, accounts in raw_specs
    ]
    manifest = build_split_manifest(module="INTCALC", fixtures=temp_fixtures, seed=seed)
    heldout_set = set(manifest.heldout_case_ids)

    return [
        fx.model_copy(
            update={"split": FixtureSplit.HELDOUT if fx.case_id in heldout_set else FixtureSplit.REPAIR}
        )
        for fx in temp_fixtures
    ]


def materialize_module_splits(fixtures_dir: Path = DEFAULT_FIXTURES_DIR) -> tuple[SplitManifest, SplitManifest]:
    """Persist fixtures/VALENGN/split.json (from existing cases) and fixtures/INTCALC/ cases + split.json."""
    valengn_cases = [
        CanonicalFixture.model_validate(json.loads(p.read_text(encoding="utf-8")))
        for p in sorted((fixtures_dir / "VALENGN").glob("*/case.json"))
    ]
    valengn_manifest = build_split_manifest(
        module="VALENGN",
        fixtures=valengn_cases,
        seed=DEFAULT_SPLIT_SEED,
        respect_existing_splits=True,
    )
    save_split_manifest(valengn_manifest, fixtures_dir / "VALENGN" / "split.json")

    intcalc_cases = generate_intcalc_boundary_fixtures(seed=DEFAULT_SPLIT_SEED)
    for fx in intcalc_cases:
        case_path = fixtures_dir / "INTCALC" / fx.case_id / "case.json"
        case_path.parent.mkdir(parents=True, exist_ok=True)
        case_path.write_text(fx.model_dump_json(indent=2) + "\n", encoding="utf-8")

    intcalc_manifest = build_split_manifest(
        module="INTCALC",
        fixtures=intcalc_cases,
        seed=DEFAULT_SPLIT_SEED,
    )
    save_split_manifest(intcalc_manifest, fixtures_dir / "INTCALC" / "split.json")
    return valengn_manifest, intcalc_manifest


def generate_pic_boundary_fixtures(
    module: str,
    *,
    samples_dir: Path = REPO_ROOT / "samples" / "cobol-banking-masterclass",
    seed: str = DEFAULT_SPLIT_SEED,
    heldout_ratio: Decimal = Decimal("0.30"),
) -> tuple[list[CanonicalFixture], SplitManifest]:
    """Generate deterministic PIC & 88-level boundary CanonicalFixtures (origin='boundary') from COBOL copybooks/sources.

    Never modifies committed fixtures/<MODULE> files; returns partitioned fixtures + deterministic SplitManifest.
    """
    from backend.sandboxes.copybook_parser import load_standard_copybooks

    module_upper = module.strip().upper()
    copybooks = load_standard_copybooks(samples_dir)
    specs: list[tuple[str, str, dict[str, object]]] = []

    if module_upper == "INTCALC":
        acctrec = copybooks.get("ACCTREC.cpy")
        acct_type_field = acctrec.get_field("ACCT-TYPE") if acctrec else None
        acct_status_field = acctrec.get_field("ACCT-STATUS") if acctrec else None
        acct_types = (
            [v for c in acct_type_field.conditions for v in c.values if len(v) == 2]
            if acct_type_field and acct_type_field.conditions
            else ["CH", "SV", "MM", "CD", "LN", "MG", "CC"]
        )
        statuses = (
            [v for c in acct_status_field.conditions for v in c.values if len(v) == 1]
            if acct_status_field and acct_status_field.conditions
            else ["A", "C", "F", "D"]
        )
        # Deterministic PIC S9(13)V99, S9(3)V9(6), and PIC 9(8) boundaries derived from ACCTREC copybook.
        bal_boundaries = ["0.00", "-100.00", "100.00", "9999999999.99"]
        rate_boundaries = ["0.000000", "0.018000", "0.052500"]
        dates = [("20240229", "20260331"), ("00000000", "20260302"), ("20260309", "20260310")]

        idx = 1
        for atype in acct_types[:7]:
            bal = bal_boundaries[(idx - 1) % len(bal_boundaries)]
            rate = rate_boundaries[(idx - 1) % len(rate_boundaries)]
            last_stmt, as_of = dates[(idx - 1) % len(dates)]
            specs.append(
                (
                    f"INTCALC-PIC-{idx:04d}",
                    as_of,
                    {
                        "accounts": [
                            {
                                "ACCT-NUMBER": f"PICBND000000{idx:04d}",
                                "ACCT-TYPE": atype,
                                "ACCT-STATUS": statuses[0] if idx % 4 != 0 else statuses[1 % len(statuses)],
                                "ACCT-CURRENT-BAL": bal,
                                "ACCT-INTEREST-RATE": rate,
                                "ACCT-OPEN-DATE": "20240101",
                                "ACCT-LAST-STMT-DATE": last_stmt,
                            }
                        ]
                    },
                )
            )
            idx += 1
    elif module_upper == "VALENGN":
        # Derive boundary inputs from VALENGN LINKAGE PIC X(4) / PIC X(80) and date/amount/Luhn rules.
        raw_cases = [
            ("20260329", "VACT", "BNKA000100000011".ljust(80)),
            ("20260329", "VACT", "ZZZZ 0010000001A".ljust(80)),
            ("20260329", "VDAT", "19000229".ljust(80)),  # Century non-leap
            ("20260329", "VDAT", "20000229".ljust(80)),  # 400-year leap
            ("20260329", "VAMT", "000000000000000".ljust(80)),
            ("20260329", "VAMT", "999999999999999".ljust(80)),
            ("20260329", "LUHN", "4539148803436467".ljust(80)),
            ("20260329", "FULL", "BNKA000100000011    20240229".ljust(80)),
            ("20260329", "NOOP", "EDGE".ljust(80)),
        ]
        for idx, (as_of, fn_code, inp) in enumerate(raw_cases, start=1):
            specs.append(
                (
                    f"VALENGN-PIC-{idx:04d}",
                    as_of,
                    {"function_code": fn_code, "input_data": inp},
                )
            )
    else:
        raise SplitGuardError(f"PIC boundary generator unsupported for module {module_upper!r}")

    temp_fixtures = [
        CanonicalFixture(
            case_id=cid,
            module=module_upper,
            split=FixtureSplit.REPAIR,
            as_of_date=as_of,
            origin=FixtureOrigin.BOUNDARY,
            inputs=inputs,
        )
        for cid, as_of, inputs in specs
    ]
    manifest = build_split_manifest(
        module=module_upper,
        fixtures=temp_fixtures,
        seed=seed,
        heldout_ratio=heldout_ratio,
    )
    heldout_set = set(manifest.heldout_case_ids)
    partitioned = [
        fx.model_copy(
            update={"split": FixtureSplit.HELDOUT if fx.case_id in heldout_set else FixtureSplit.REPAIR}
        )
        for fx in temp_fixtures
    ]
    return partitioned, manifest

