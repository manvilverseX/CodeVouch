"""Deterministic SHA-256 evidence digests recorded in C8 audit event payloads.

Each digest is sha256(canonical_json(value)) using the same canonical JSON as the audit chain
(sorted keys, no whitespace, UTF-8, decimals as strings, floats rejected), so anyone holding the
artifact (rules, fixtures, Java source, parity results) can recompute it and compare it with the
hash-chained event. The chain itself is unchanged: these are ordinary payload fields.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Sequence

from backend.audit.ledger import canonical_json
from backend.core.contracts import (
    CanonicalFixture,
    ChangeUnit,
    ExtractedRule,
    FixtureSplit,
    ParityResult,
    TokenLedgerEntry,
)
from backend.sandboxes.fixture_split import SplitGuardError, load_split_manifest

EVIDENCE_HASH_ALGORITHM = "sha256(canonical_json)"


def sha256_canonical(value: Any) -> str:
    """SHA-256 hex digest of the C8 canonical JSON of value."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_text(text: str) -> str:
    """SHA-256 hex digest of UTF-8 text with LF line endings (Java source, COBOL source)."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def rules_digest(rules: Sequence[ExtractedRule]) -> str:
    return sha256_canonical([r.model_dump(mode="json") for r in rules])


def fixtures_digest(fixtures: Sequence[CanonicalFixture]) -> str:
    return sha256_canonical([fx.model_dump(mode="json") for fx in fixtures])


def parity_digest(results: Sequence[ParityResult]) -> str:
    return sha256_canonical([r.model_dump(mode="json") for r in results])


def module_source_digest(module: str, samples_dir: Path) -> str | None:
    path = samples_dir / f"{module.strip().upper()}.cbl"
    if not path.is_file():
        return None
    return sha256_text(path.read_text(encoding="utf-8"))


def split_manifest_digest(module: str, fixtures_dir: Path) -> str | None:
    """integrity_sha256 of the frozen split.json, or None when absent or failing its own check."""
    try:
        return load_split_manifest(fixtures_dir / module.strip().upper() / "split.json").integrity_sha256
    except SplitGuardError:
        return None


def fixture_evidence(
    fixtures: Sequence[CanonicalFixture],
    *,
    module: str,
    fixtures_dir: Path,
) -> dict[str, Any]:
    """Which cases were used, by split, plus their digest and the split manifest's integrity hash."""
    return {
        "fixtures_sha256": fixtures_digest(fixtures),
        "repair_case_ids": [fx.case_id for fx in fixtures if fx.split == FixtureSplit.REPAIR],
        "heldout_case_ids": [fx.case_id for fx in fixtures if fx.split == FixtureSplit.HELDOUT],
        "split_manifest_sha256": split_manifest_digest(module, fixtures_dir),
    }


def change_evidence(change: ChangeUnit) -> dict[str, Any]:
    """Digests binding a change's Java source to the parity results that were recorded for it."""
    return {
        "change_id": change.change_id,
        "java_sha256": sha256_text(change.java_code),
        "parity_sha256": parity_digest(change.parity_results),
        "evidence_valid": change.evidence_valid,
    }


def models_used(entries: Sequence[TokenLedgerEntry]) -> list[str]:
    return sorted({e.model for e in entries})
