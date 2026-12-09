"""Stage 1: Business-rule extraction from executable COBOL statements with static verification."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.core.contracts import (
    ExtractedRule,
    FaultMode,
    RuleCategory,
    SourceLineRange,
    TokenLedgerEntry,
)
from backend.core.gemini_client import GeminiClient

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"

_COPY_RE = re.compile(r"\bCOPY\s+([A-Z0-9_-]+)\s*\.", re.IGNORECASE)
_COBOL_SYMBOL_RE = re.compile(r"\b(?:[A-Z]{2,}(?:-[A-Z0-9]+)+|\d{4}-[A-Z0-9-]+)\b")
_COBOL_VERBS = frozenset(
    {
        "ACCEPT",
        "ADD",
        "CALL",
        "CLOSE",
        "COMPUTE",
        "DISPLAY",
        "DIVIDE",
        "ELSE",
        "END-EVALUATE",
        "END-IF",
        "END-PERFORM",
        "EVALUATE",
        "EXIT",
        "GOBACK",
        "IF",
        "INITIALIZE",
        "INSPECT",
        "MOVE",
        "MULTIPLY",
        "OPEN",
        "PERFORM",
        "READ",
        "ROUNDED",
        "SET",
        "START",
        "STOP",
        "STRING",
        "SUBTRACT",
        "TALLYING",
        "UNTIL",
        "VARYING",
        "WHEN",
        "WRITE",
    }
)


class Stage1Error(Exception):
    """Structured Stage 1 error mapped to C9 ErrorEnvelope."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def load_module_sources(module: str, samples_dir: Path | None = None) -> dict[str, list[str]]:
    """Read pinned <MODULE>.cbl and referenced .cpy copybooks read-only."""
    base_dir = samples_dir or DEFAULT_SAMPLES_DIR
    module_upper = module.strip().upper()
    main_name = f"{module_upper}.cbl"
    main_path = base_dir / main_name
    if not main_path.is_file():
        raise Stage1Error("MODULE_NOT_FOUND", f"COBOL source '{main_name}' not found.")

    main_lines = main_path.read_text(encoding="utf-8").splitlines()
    sources: dict[str, list[str]] = {main_name: main_lines}

    for line in main_lines:
        if _is_cobol_comment(line):
            continue
        match = _COPY_RE.search(line)
        if match:
            copy_name = f"{match.group(1).upper()}.cpy"
            copy_path = base_dir / copy_name
            if copy_path.is_file() and copy_name not in sources:
                sources[copy_name] = copy_path.read_text(encoding="utf-8").splitlines()
    return sources


def _is_cobol_comment(line: str) -> bool:
    """Return True if a COBOL line is blank or a comment (col 7 *// or inline *>)."""
    stripped = line.strip()
    if not stripped:
        return True
    if len(line) >= 7 and line[6] in ("*", "/"):
        return True
    if stripped.startswith("*>") or stripped.startswith("*"):
        return True
    return False


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def verify_rule_static(
    ranges: list[SourceLineRange],
    sources: dict[str, list[str]],
) -> tuple[list[str], bool, list[str]]:
    """Verify 1-based physical line ranges point to real executable COBOL statements."""
    if not ranges:
        return [], False, ["missing_line_ranges"]

    symbols: set[str] = set()
    extra_flags: list[str] = []
    all_ranges_valid = True

    for r in ranges:
        file_lines = sources.get(r.file)
        if file_lines is None:
            all_ranges_valid = False
            extra_flags.append(f"unknown_file:{r.file}")
            continue
        if r.start < 1 or r.end > len(file_lines):
            all_ranges_valid = False
            extra_flags.append(f"line_out_of_bounds:{r.file}:{r.start}-{r.end}")
            continue

        exec_lines = [
            file_lines[idx]
            for idx in range(r.start - 1, r.end)
            if not _is_cobol_comment(file_lines[idx])
        ]
        if not exec_lines:
            all_ranges_valid = False
            extra_flags.append(f"comment_or_blank_only:{r.file}:{r.start}-{r.end}")
            continue

        for exec_line in exec_lines:
            upper_line = exec_line.upper()
            for sym in _COBOL_SYMBOL_RE.findall(upper_line):
                symbols.add(sym)
            for token in re.findall(r"[A-Z][A-Z0-9-]*", upper_line):
                if token in _COBOL_VERBS:
                    symbols.add(token)

    sorted_symbols = sorted(symbols)
    static_verified = all_ranges_valid and len(sorted_symbols) > 0
    if all_ranges_valid and not sorted_symbols:
        extra_flags.append("no_executable_symbols_found")
    return sorted_symbols, static_verified, extra_flags


def _format_stage1_prompt(module: str, sources: dict[str, list[str]]) -> str:
    numbered_blocks: list[str] = []
    for fname, lines in sources.items():
        numbered = "\n".join(f"{idx}: {line}" for idx, line in enumerate(lines, start=1))
        numbered_blocks.append(f"=== FILE: {fname} ===\n{numbered}")
    joined_sources = "\n\n".join(numbered_blocks)

    return (
        f"You are analyzing legacy COBOL module {module}.\n"
        "Extract business rules strictly from EXECUTABLE COBOL STATEMENTS.\n"
        "Treat COBOL comments (* or *>) ONLY as unverified claims to verify (put them in comment_claims), NEVER as ground truth.\n"
        "Do NOT mint rule IDs (no R-... IDs); the backend assigns IDs.\n"
        "Cite exact 1-based physical line ranges using the line numbers shown below.\n"
        "Return ONLY valid JSON of the form:\n"
        '{"rules": [{"statement": "...", "category": "rounding|daycount|validation|tiering|status|io", '
        '"lines": [{"file": "...", "start": 1, "end": 1}], '
        '"risk_flags": ["..."], "comment_claims": ["..."]}]}\n\n'
        f"{joined_sources}"
    )


def extract_rules(
    *,
    module: str,
    run_id: str,
    gemini_client: GeminiClient,
    samples_dir: Path | None = None,
    fault: str | FaultMode | None = None,
) -> tuple[list[ExtractedRule], TokenLedgerEntry]:
    """Run Stage 1 rule extraction and static 1-based line/symbol verification."""
    module_upper = module.strip().upper()
    sources = load_module_sources(module_upper, samples_dir=samples_dir)
    prompt = _format_stage1_prompt(module_upper, sources)

    call_result = gemini_client.generate(
        run_id=run_id,
        feature="stage1",
        prompt=prompt,
        fault=fault,
    )

    try:
        parsed = json.loads(_strip_json_fences(call_result.text))
    except json.JSONDecodeError as exc:
        raise Stage1Error("STAGE1_BAD_JSON", f"Stage 1 Gemini output was not valid JSON: {exc}") from exc

    raw_rules: list[dict[str, Any]] = parsed.get("rules", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_rules, list):
        raise Stage1Error("STAGE1_INVALID_SCHEMA", "Stage 1 output 'rules' field must be a list.")

    extracted: list[ExtractedRule] = []
    for idx, item in enumerate(raw_rules, start=1):
        if not isinstance(item, dict):
            continue
        rule_id = f"R-{module_upper}-{idx:03d}"
        raw_lines = item.get("lines") or item.get("source_lines") or []
        line_ranges = [SourceLineRange.model_validate(lr) for lr in raw_lines]
        category_raw = str(item.get("category", "validation")).strip().lower()
        try:
            category = RuleCategory(category_raw)
        except ValueError:
            category = RuleCategory.VALIDATION

        verified_symbols, static_verified, extra_flags = verify_rule_static(line_ranges, sources)
        risk_flags = [str(f) for f in item.get("risk_flags", [])] + extra_flags
        comment_claims = [str(c) for c in item.get("comment_claims", [])]

        extracted.append(
            ExtractedRule(
                rule_id=rule_id,
                module=module_upper,
                statement=str(item.get("statement", "")).strip(),
                category=category,
                lines=line_ranges,
                risk_flags=risk_flags,
                comment_claims=comment_claims,
                verified_symbols=verified_symbols,
                static_verified=static_verified,
            )
        )

    return extracted, call_result.ledger_entry
