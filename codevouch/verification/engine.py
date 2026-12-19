"""High-level public verification API uniting offline and local execution with deterministic comparison."""

from __future__ import annotations

import hashlib
from pathlib import Path
import platform
from typing import Any

from codevouch.comparison.engine import compare_case
from codevouch.comparison.policies import resolve_policy
from codevouch.config import MAX_SOURCE_BYTES, check_file_size, load_config, resolve_declared_path
from codevouch.exceptions import (
    ConfigurationError,
    ExecutionError,
    TimeoutExecutionError,
    UnsupportedProgramError,
)
from codevouch.execution.docker_runner import SUPPORTED_LANGUAGES, execute_pair_in_sandbox
from codevouch.execution.offline import MAX_DATA_BYTES, load_json_or_text, normalize_case_outputs
from codevouch.models import (
    CaseResult,
    ComparisonPolicy,
    ComparisonStatus,
    VerificationResult,
    VerificationSummary,
)

ENGINE_VERSION = "0.2.0"


def sha256_file(path: Path) -> str:
    """Compute SHA-256 normalizing CRLF to LF for cross-platform reproducibility."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def build_summary(cases: list[CaseResult]) -> VerificationSummary:
    """Compute honest VerificationSummary. Never returns PASS when errors or zero cases exist."""
    total = len(cases)
    counts = {s: 0 for s in ComparisonStatus}
    for c in cases:
        counts[c.status] += 1

    matched = counts[ComparisonStatus.MATCH]
    agreement = round((matched / total) * 100.0, 2) if total > 0 else 0.0

    has_error = (
        counts[ComparisonStatus.COMPILATION_ERROR] > 0
        or counts[ComparisonStatus.EXECUTION_ERROR] > 0
        or counts[ComparisonStatus.TIMEOUT] > 0
    )
    has_unsupported = counts[ComparisonStatus.UNSUPPORTED] > 0
    has_mismatch = (
        counts[ComparisonStatus.VALUE_MISMATCH] > 0
        or counts[ComparisonStatus.MISSING_FIELD] > 0
        or counts[ComparisonStatus.EXTRA_FIELD] > 0
        or counts[ComparisonStatus.FORMAT_MISMATCH] > 0
    )
    has_inconclusive = counts[ComparisonStatus.INCONCLUSIVE] > 0

    if total == 0:
        verdict = "INCONCLUSIVE"
        exit_code = 2
    elif has_error:
        verdict = "ERROR"
        exit_code = 3
    elif has_unsupported:
        verdict = "UNSUPPORTED"
        exit_code = 4
    elif has_mismatch:
        verdict = "FAIL"
        exit_code = 1
    elif has_inconclusive:
        verdict = "INCONCLUSIVE"
        exit_code = 1
    else:
        verdict = "PASS"
        exit_code = 0

    return VerificationSummary(
        total_cases=total,
        matched=matched,
        value_mismatches=counts[ComparisonStatus.VALUE_MISMATCH],
        missing_fields=counts[ComparisonStatus.MISSING_FIELD],
        extra_fields=counts[ComparisonStatus.EXTRA_FIELD],
        format_mismatches=counts[ComparisonStatus.FORMAT_MISMATCH],
        compilation_errors=counts[ComparisonStatus.COMPILATION_ERROR],
        execution_errors=counts[ComparisonStatus.EXECUTION_ERROR],
        timeouts=counts[ComparisonStatus.TIMEOUT],
        unsupported=counts[ComparisonStatus.UNSUPPORTED],
        inconclusive=counts[ComparisonStatus.INCONCLUSIVE],
        agreement_pct=agreement,
        verdict=verdict,  # type: ignore[arg-type]
        exit_code=exit_code,
    )


def compare_outputs(
    expected: str | Path | dict[str, Any] | list[Any],
    actual: str | Path | dict[str, Any] | list[Any],
    *,
    name: str = "output-comparison",
    policy: str | ComparisonPolicy | None = None,
    original_language: str = "cobol",
    translated_language: str = "java",
) -> VerificationResult:
    """Compare recorded expected and actual outputs offline (MODE A)."""
    pol = resolve_policy(policy)
    input_hashes: dict[str, str] = {}

    if isinstance(expected, (str, Path)):
        exp_path = Path(expected)
        exp_raw = load_json_or_text(exp_path)
        input_hashes[f"expected:{exp_path.name}"] = sha256_file(exp_path)
    else:
        exp_raw = expected

    if isinstance(actual, (str, Path)):
        act_path = Path(actual)
        act_raw = load_json_or_text(act_path)
        input_hashes[f"actual:{act_path.name}"] = sha256_file(act_path)
    else:
        act_raw = actual

    exp_map = normalize_case_outputs(exp_raw, label="expected")
    act_map = normalize_case_outputs(act_raw, label="actual")

    all_ids = list(exp_map.keys()) + [k for k in act_map.keys() if k not in exp_map]
    if not all_ids:
        raise ConfigurationError("Cannot compare empty test suites (0 cases found).", code="EMPTY_TEST_SUITE")

    cases: list[CaseResult] = []
    for cid in all_ids:
        if cid not in exp_map:
            cases.append(
                CaseResult(
                    case_id=cid,
                    status=ComparisonStatus.EXTRA_FIELD,
                    expected=None,
                    actual=act_map[cid],
                    error_message=f"Case '{cid}' exists in actual outputs but is missing from expected outputs.",
                )
            )
            continue
        if cid not in act_map:
            cases.append(
                CaseResult(
                    case_id=cid,
                    status=ComparisonStatus.MISSING_FIELD,
                    expected=exp_map[cid],
                    actual=None,
                    error_message=f"Case '{cid}' exists in expected outputs but is missing from actual outputs.",
                )
            )
            continue
        cases.append(compare_case(cid, exp_map[cid], act_map[cid], policy=pol))

    summary = build_summary(cases)
    limitations = [
        "Behavioural agreement applies only to the evaluated test cases and does not establish mathematical equivalence across all inputs.",
        "Mode A compares recorded outputs without recompiling or executing source programs.",
    ]
    if pol.percent_symbol.value == "ignore":
        limitations.append("Policy ignores '%' after numeric rates (legacy compatibility mode).")

    return VerificationResult(
        name=name,
        engine_version=ENGINE_VERSION,
        mode="offline",
        original_language=original_language,
        translated_language=translated_language,
        policy=pol,
        input_hashes=input_hashes,
        cases=cases,
        summary=summary,
        limitations=limitations,
        environment={"python": platform.python_version(), "os": platform.system()},
    )


def _paired_items_to_case_results(
    executed: list[dict[str, Any]],
    policy: ComparisonPolicy,
) -> list[CaseResult]:
    cases: list[CaseResult] = []
    for item in executed:
        cid = item["case_id"]
        dur = int(item.get("duration_ms", 0))
        if not item.get("orig_ok", True):
            status = ComparisonStatus.TIMEOUT if item.get("orig_phase") == "timeout" else ComparisonStatus.EXECUTION_ERROR
            cases.append(CaseResult(case_id=cid, status=status, error_message=f"original: {item.get('orig_error')}", duration_ms=dur))
            continue
        if not item.get("trans_ok", True):
            status = ComparisonStatus.TIMEOUT if item.get("trans_phase") == "timeout" else ComparisonStatus.EXECUTION_ERROR
            cases.append(CaseResult(case_id=cid, status=status, error_message=f"translated: {item.get('trans_error')}", duration_ms=dur))
            continue
        cases.append(compare_case(cid, item["expected"], item["actual"], policy=policy, duration_ms=dur))
    return cases


_SANDBOX_LIMITATIONS = [
    "Behavioural agreement applies only to the evaluated test cases and does not establish mathematical equivalence across all inputs.",
    "Mode B compiled and executed both programs inside ephemeral isolated Docker containers (--network none, --read-only, --cap-drop ALL, --memory 512m, --pids-limit 128, non-root).",
]


def verify_from_config(
    config_path: str | Path,
    *,
    mode_override: str | None = None,
    policy_override: str | ComparisonPolicy | None = None,
) -> VerificationResult:
    """Verify a COBOL/Java pair declaratively from `codevouch.yaml`."""
    cfg, base_dir = load_config(config_path)
    mode = (mode_override or cfg.mode).strip().lower()
    if mode not in ("offline", "sandbox", "local"):
        raise UnsupportedProgramError(
            f"Unsupported verification mode {mode!r}. Supported: offline, sandbox (local aliases sandbox).",
            code="UNSUPPORTED_MODE",
        )

    pol = resolve_policy(policy_override) if policy_override is not None else cfg.comparison
    orig_path = resolve_declared_path(base_dir, cfg.original.source)
    trans_path = resolve_declared_path(base_dir, cfg.translated.source)

    source_hashes: dict[str, str] = {}
    check_file_size(orig_path, max_bytes=MAX_SOURCE_BYTES, label="Original source")
    source_hashes[f"original:{orig_path.name}"] = sha256_file(orig_path)
    check_file_size(trans_path, max_bytes=MAX_SOURCE_BYTES, label="Translated source")
    source_hashes[f"translated:{trans_path.name}"] = sha256_file(trans_path)

    orig_lang = cfg.original.language.strip().lower()
    trans_lang = cfg.translated.language.strip().lower()
    if orig_lang not in SUPPORTED_LANGUAGES or trans_lang not in SUPPORTED_LANGUAGES:
        raise UnsupportedProgramError(
            f"Unsupported language pair: {cfg.original.language} -> {cfg.translated.language}.",
            code="UNSUPPORTED_LANGUAGE",
        )

    copybook_paths: list[Path] = []
    for cb in cfg.original.copybooks:
        cb_p = resolve_declared_path(base_dir, cb)
        check_file_size(cb_p, max_bytes=MAX_SOURCE_BYTES, label="Copybook")
        copybook_paths.append(cb_p)
        source_hashes[f"copybook:{cb_p.name}"] = sha256_file(cb_p)

    name = cfg.name or f"{orig_path.stem}-vs-{trans_path.stem}"

    if mode == "offline":
        exp_raw = cfg.expected_outputs or cfg.original.recorded_output
        act_raw = cfg.actual_outputs or cfg.translated.recorded_output
        if not exp_raw or not act_raw:
            raise ConfigurationError(
                "Offline mode requires expected_outputs/original.recorded_output and "
                "actual_outputs/translated.recorded_output.",
                code="RECORDED_OUTPUTS_MISSING",
            )
        exp_path = resolve_declared_path(base_dir, exp_raw)
        act_path = resolve_declared_path(base_dir, act_raw)
        check_file_size(exp_path, max_bytes=MAX_DATA_BYTES, label="Expected outputs")
        check_file_size(act_path, max_bytes=MAX_DATA_BYTES, label="Actual outputs")
        res = compare_outputs(
            exp_path,
            act_path,
            name=name,
            policy=pol,
            original_language=orig_lang,
            translated_language=trans_lang,
        )
        hashes = dict(res.input_hashes)
        if cfg.fixtures:
            fx_path = resolve_declared_path(base_dir, cfg.fixtures)
            if fx_path.is_file():
                check_file_size(fx_path, max_bytes=MAX_DATA_BYTES, label="Fixtures")
                hashes[f"fixtures:{fx_path.name}"] = sha256_file(fx_path)
        return res.model_copy(update={"source_hashes": source_hashes, "input_hashes": hashes})

    # MODE B: Hardened Docker sandbox execution (never runs source code on the host).
    if not cfg.fixtures:
        raise ConfigurationError("Sandbox mode requires 'fixtures' path in codevouch.yaml.", code="FIXTURES_REQUIRED")
    fx_path = resolve_declared_path(base_dir, cfg.fixtures)
    check_file_size(fx_path, max_bytes=MAX_DATA_BYTES, label="Fixtures")
    fx_data = load_json_or_text(fx_path, reject_floats=True)
    if isinstance(fx_data, dict) and isinstance(fx_data.get("cases"), list):
        raw_cases = fx_data["cases"]
    elif isinstance(fx_data, list):
        raw_cases = fx_data
    else:
        raise ConfigurationError("Fixtures JSON must be a list of cases or {'cases': [...]}.", code="INVALID_FIXTURES")
    if not raw_cases:
        raise ConfigurationError("Cannot execute empty fixtures list (0 cases).", code="EMPTY_TEST_SUITE")

    input_hashes = {f"fixtures:{fx_path.name}": sha256_file(fx_path)}
    try:
        executed = execute_pair_in_sandbox(
            original_language=orig_lang,
            original_source=orig_path,
            translated_language=trans_lang,
            translated_source=trans_path,
            cases=raw_cases,
            copybooks=copybook_paths,
            compile_timeout_s=cfg.compile_timeout_s,
            run_timeout_s=cfg.timeout_s,
        )
    except TimeoutExecutionError as exc:
        err_case = CaseResult(
            case_id="execution",
            status=ComparisonStatus.TIMEOUT,
            error_message=exc.message,
        )
        return VerificationResult(
            name=name,
            engine_version=ENGINE_VERSION,
            mode="sandbox",
            original_language=orig_lang,
            translated_language=trans_lang,
            policy=pol,
            source_hashes=source_hashes,
            input_hashes=input_hashes,
            cases=[err_case],
            summary=build_summary([err_case]),
            limitations=list(_SANDBOX_LIMITATIONS),
            environment={"python": platform.python_version(), "os": platform.system()},
        )
    except ExecutionError as exc:
        status = ComparisonStatus.COMPILATION_ERROR if exc.code == "COMPILATION_ERROR" else ComparisonStatus.EXECUTION_ERROR
        err_case = CaseResult(
            case_id="execution",
            status=status,
            error_message=exc.message,
        )
        return VerificationResult(
            name=name,
            engine_version=ENGINE_VERSION,
            mode="sandbox",
            original_language=orig_lang,
            translated_language=trans_lang,
            policy=pol,
            source_hashes=source_hashes,
            input_hashes=input_hashes,
            cases=[err_case],
            summary=build_summary([err_case]),
            limitations=list(_SANDBOX_LIMITATIONS),
            environment={"python": platform.python_version(), "os": platform.system()},
        )

    cases = _paired_items_to_case_results(executed, pol)
    return VerificationResult(
        name=name,
        engine_version=ENGINE_VERSION,
        mode="sandbox",
        original_language=orig_lang,
        translated_language=trans_lang,
        policy=pol,
        source_hashes=source_hashes,
        input_hashes=input_hashes,
        cases=cases,
        summary=build_summary(cases),
        limitations=list(_SANDBOX_LIMITATIONS),
        environment={"python": platform.python_version(), "os": platform.system()},
    )


def verify(
    *,
    original: str | Path,
    translated: str | Path,
    test_cases: str | Path | list[dict[str, Any]] | None = None,
    expected_outputs: str | Path | dict[str, Any] | list[Any] | None = None,
    actual_outputs: str | Path | dict[str, Any] | list[Any] | None = None,
    original_language: str = "cobol",
    translated_language: str = "java",
    copybooks: list[str | Path] | None = None,
    policy: str | ComparisonPolicy | None = None,
    mode: str = "offline",
    compile_timeout_s: int = 60,
    timeout_s: int = 15,
    name: str | None = None,
) -> VerificationResult:
    """Public Python API to verify a legacy/translated program pair.

    - In `mode="offline"` (Mode A, default), compares `expected_outputs` and `actual_outputs`
      deterministically without compilers, Docker, or AI keys.
    - In `mode="local"` (Mode B), compiles and executes both programs locally on `test_cases`
      using isolated temporary directories and compares outputs deterministically.
    """
    orig_path = Path(original)
    trans_path = Path(translated)
    check_file_size(orig_path, max_bytes=MAX_SOURCE_BYTES, label="Original source")
    check_file_size(trans_path, max_bytes=MAX_SOURCE_BYTES, label="Translated source")

    source_hashes = {
        f"original:{orig_path.name}": sha256_file(orig_path),
        f"translated:{trans_path.name}": sha256_file(trans_path),
    }
    pol = resolve_policy(policy)
    run_name = name or f"{orig_path.stem}-vs-{trans_path.stem}"

    if mode == "offline":
        if expected_outputs is None or actual_outputs is None:
            raise ConfigurationError(
                "Offline verify() requires both expected_outputs and actual_outputs.",
                code="RECORDED_OUTPUTS_MISSING",
            )
        res = compare_outputs(
            expected_outputs,
            actual_outputs,
            name=run_name,
            policy=pol,
            original_language=original_language,
            translated_language=translated_language,
        )
        return res.model_copy(update={"source_hashes": source_hashes})

    if mode not in ("sandbox", "local"):
        raise UnsupportedProgramError(
            f"Unsupported verify() mode {mode!r}. Supported: offline, sandbox (local aliases sandbox).",
            code="UNSUPPORTED_MODE",
        )

    if test_cases is None:
        raise ConfigurationError("Sandbox verify() requires test_cases.", code="FIXTURES_REQUIRED")
    if isinstance(test_cases, (str, Path)):
        fx_path = Path(test_cases)
        check_file_size(fx_path, max_bytes=MAX_DATA_BYTES, label="Fixtures")
        fx_data = load_json_or_text(fx_path, reject_floats=True)
        input_hashes = {f"fixtures:{fx_path.name}": sha256_file(fx_path)}
    else:
        fx_data = test_cases
        input_hashes = {}

    if isinstance(fx_data, dict) and isinstance(fx_data.get("cases"), list):
        raw_cases = fx_data["cases"]
    elif isinstance(fx_data, list):
        raw_cases = fx_data
    else:
        raise ConfigurationError("test_cases must be a list of cases or {'cases': [...]}.", code="INVALID_FIXTURES")
    if not raw_cases:
        raise ConfigurationError("Cannot execute empty test_cases (0 cases).", code="EMPTY_TEST_SUITE")

    cb_paths = [Path(p) for p in (copybooks or [])]
    for cb in cb_paths:
        check_file_size(cb, max_bytes=MAX_SOURCE_BYTES, label="Copybook")
        source_hashes[f"copybook:{cb.name}"] = sha256_file(cb)

    try:
        executed = execute_pair_in_sandbox(
            original_language=original_language,
            original_source=orig_path,
            translated_language=translated_language,
            translated_source=trans_path,
            cases=raw_cases,
            copybooks=cb_paths,
            compile_timeout_s=compile_timeout_s,
            run_timeout_s=timeout_s,
        )
    except TimeoutExecutionError as exc:
        err_case = CaseResult(case_id="execution", status=ComparisonStatus.TIMEOUT, error_message=exc.message)
        return VerificationResult(
            name=run_name,
            engine_version=ENGINE_VERSION,
            mode="sandbox",
            original_language=original_language,
            translated_language=translated_language,
            policy=pol,
            source_hashes=source_hashes,
            input_hashes=input_hashes,
            cases=[err_case],
            summary=build_summary([err_case]),
            limitations=list(_SANDBOX_LIMITATIONS),
            environment={"python": platform.python_version(), "os": platform.system()},
        )
    except ExecutionError as exc:
        status = ComparisonStatus.COMPILATION_ERROR if exc.code == "COMPILATION_ERROR" else ComparisonStatus.EXECUTION_ERROR
        err_case = CaseResult(case_id="execution", status=status, error_message=exc.message)
        return VerificationResult(
            name=run_name,
            engine_version=ENGINE_VERSION,
            mode="sandbox",
            original_language=original_language,
            translated_language=translated_language,
            policy=pol,
            source_hashes=source_hashes,
            input_hashes=input_hashes,
            cases=[err_case],
            summary=build_summary([err_case]),
            limitations=list(_SANDBOX_LIMITATIONS),
            environment={"python": platform.python_version(), "os": platform.system()},
        )

    cases = _paired_items_to_case_results(executed, pol)
    return VerificationResult(
        name=run_name,
        engine_version=ENGINE_VERSION,
        mode="sandbox",
        original_language=original_language,
        translated_language=translated_language,
        policy=pol,
        source_hashes=source_hashes,
        input_hashes=input_hashes,
        cases=cases,
        summary=build_summary(cases),
        limitations=list(_SANDBOX_LIMITATIONS),
        environment={"python": platform.python_version(), "os": platform.system()},
    )
