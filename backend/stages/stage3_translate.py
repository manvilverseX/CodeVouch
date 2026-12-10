"""Stage 3: COBOL-to-Java BigDecimal translation, C1 sandbox execution, C3 parity, and re-verification."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from backend.core.contracts import (
    SANDBOX_TIMEOUT_COMPILE_S,
    SANDBOX_TIMEOUT_RUN_S,
    CanonicalFixture,
    ChangeReviewState,
    ChangeUnit,
    DiffKind,
    ExtractedRule,
    FaultMode,
    FieldDiff,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SandboxKind,
    SandboxRunRequest,
    SandboxStatus,
    SourceLineRange,
    TokenLedgerEntry,
)
from backend.core.gemini_client import GeminiClient
from backend.core.prompt_guard import UNTRUSTED_DATA_SYSTEM_RULE, wrap_untrusted_sources
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.sandboxes.gnucobol.intcalc_driver import build_intcalc_run_request
from backend.sandboxes.gnucobol.valengn_driver import build_valengn_run_request
from backend.stages.stage1_rules import load_module_sources

_SAFE_RUN_TOKEN_RE = re.compile(r"[^A-Za-z0-9_-]")

# C16: Java writes declared channel files into args[1]. Every caller (Stage 3, repair loop,
# B0/B1/B2 held-out scoring) uses this same directory, and it is created before the run.
JAVA_OUTDIR = "out"
_JAVA_OUTDIR_KEEP = f"{JAVA_OUTDIR}/.keep"


class Stage3Error(Exception):
    """Structured Stage 3 error mapped to C9 ErrorEnvelope."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def java_coords(module: str) -> tuple[str, str]:
    """Return C16 (java_package, java_class) for a COBOL module."""
    module_upper = module.strip().upper()
    return f"com.codevouch.gen.{module_upper.lower()}", f"{module_upper.capitalize()}Translation"


def declared_channels(module: str) -> list[OutputChannel]:
    """Return C3 declared output channels for a module."""
    module_upper = module.strip().upper()
    if module_upper == "VALENGN":
        return [OutputChannel.LINKAGE, OutputChannel.STDOUT]
    if module_upper == "INTCALC":
        return [OutputChannel.INTEREST_RPT]
    return [OutputChannel.STDOUT]


def _b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64_decode(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        return base64.b64decode(raw.encode("ascii")).decode("utf-8", errors="replace")
    except Exception:
        return raw


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _classify_diff(legacy_val: str, candidate_val: str) -> DiffKind:
    if legacy_val.strip() == candidate_val.strip():
        return DiffKind.WHITESPACE
    try:
        d_leg = Decimal(legacy_val.strip())
        d_cand = Decimal(candidate_val.strip())
        if (d_leg < 0) != (d_cand < 0):
            return DiffKind.SIGN
        diff = abs(d_leg - d_cand)
        if diff <= Decimal("0.01"):
            return DiffKind.ROUNDING
        return DiffKind.TRUNCATION
    except InvalidOperation:
        if re.fullmatch(r"\d{8}", legacy_val.strip()) and re.fullmatch(r"\d{8}", candidate_val.strip()):
            return DiffKind.DATE
        return DiffKind.OTHER


def compare_channel_outputs(
    *,
    case_id: str,
    channel: OutputChannel,
    legacy_text: str,
    candidate_text: str,
) -> ParityResult:
    """Compare legacy COBOL vs Java candidate outputs on a declared C3 channel."""
    leg_clean = legacy_text.strip()
    cand_clean = candidate_text.strip()
    if leg_clean == cand_clean:
        return ParityResult(case_id=case_id, channel=channel, verdict=ParityVerdict.MATCH, diffs=[])

    diffs: list[FieldDiff] = []
    compared_as_dict = False
    try:
        leg_json = json.loads(leg_clean)
        cand_json = json.loads(cand_clean)
        if isinstance(leg_json, dict) and isinstance(cand_json, dict):
            compared_as_dict = True
            for key in sorted(set(leg_json) | set(cand_json)):
                l_val = str(leg_json.get(key, ""))
                c_val = str(cand_json.get(key, ""))
                if l_val.strip() != c_val.strip():
                    diffs.append(
                        FieldDiff(
                            record=1,
                            field=str(key),
                            pic="X",
                            legacy=l_val,
                            candidate=c_val,
                            kind=_classify_diff(l_val, c_val),
                        )
                    )
    except json.JSONDecodeError:
        pass

    if not compared_as_dict:
        leg_lines = leg_clean.splitlines()
        cand_lines = cand_clean.splitlines()
        for idx in range(max(len(leg_lines), len(cand_lines))):
            l_line = leg_lines[idx] if idx < len(leg_lines) else ""
            c_line = cand_lines[idx] if idx < len(cand_lines) else ""
            if l_line.strip() != c_line.strip():
                diffs.append(
                    FieldDiff(
                        record=idx + 1,
                        field="line",
                        pic="X",
                        legacy=l_line,
                        candidate=c_line,
                        kind=_classify_diff(l_line, c_line),
                    )
                )

    verdict = ParityVerdict.MATCH if not diffs else ParityVerdict.MISMATCH
    return ParityResult(case_id=case_id, channel=channel, verdict=verdict, diffs=diffs)


def java_collect_targets(module: str) -> list[str]:
    """Output keys collected from a C16 Java run for a module's declared channels."""
    targets = ["stdout", "stderr"]
    if OutputChannel.INTEREST_RPT in declared_channels(module):
        targets.extend([f"{JAVA_OUTDIR}/{OutputChannel.INTEREST_RPT.value}", OutputChannel.INTEREST_RPT.value])
    return targets


def build_java_run_request(
    *,
    module: str,
    java_code: str,
    case_json: str,
    as_of_date: str,
    job_id: str,
    java_package: str | None = None,
    java_class: str | None = None,
) -> SandboxRunRequest:
    """C1 request that compiles and runs a C16 Java translation on one case.

    Shared by Stage 3, the repair loop and every benchmark arm, so all of them run Java
    the same way: case.json at args[0], the pre-created output directory at args[1].
    """
    default_package, default_class = java_coords(module)
    java_package = java_package or default_package
    java_class = java_class or default_class
    module_lower = module.strip().lower()
    return SandboxRunRequest(
        job_id=job_id,
        kind=SandboxKind.RUN,
        workdir_files={
            f"src/com/codevouch/gen/{module_lower}/{java_class}.java": _b64_encode(java_code),
            "case.json": _b64_encode(case_json),
            _JAVA_OUTDIR_KEEP: "",
        },
        entrypoint=f"{java_package}.{java_class}",
        args=["case.json", JAVA_OUTDIR],
        env={"AS_OF_DATE": as_of_date},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=java_collect_targets(module),
    )


def build_legacy_run_request(module: str, fixture: CanonicalFixture, *, job_id: str) -> SandboxRunRequest:
    """C1 request that runs the unmodified legacy COBOL on one fixture.

    The single routing point for the legacy oracle: Stage 3 and held-out scoring both call it.
    Raises ValueError when the fixture does not fit the module's input layout.
    """
    module_upper = module.strip().upper()
    fx_json = fixture.model_dump(mode="json")
    if module_upper == "VALENGN":
        return build_valengn_run_request(fx_json, job_id=job_id)
    if module_upper == "INTCALC":
        return build_intcalc_run_request(fx_json, job_id=job_id)
    cobol_collect = ["stdout", "stderr"]
    if OutputChannel.INTEREST_RPT in declared_channels(module_upper):
        cobol_collect.append(OutputChannel.INTEREST_RPT.value)
    return SandboxRunRequest(
        job_id=job_id,
        kind=SandboxKind.RUN,
        workdir_files={"case.json": _b64_encode(fixture.model_dump_json())},
        entrypoint=module_upper,
        env={"AS_OF_DATE": fixture.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=cobol_collect,
    )


def legacy_channel_text(outputs: dict[str, str], channel: OutputChannel) -> str:
    """Decoded legacy COBOL output for the channel compared in parity."""
    if channel == OutputChannel.INTEREST_RPT:
        return _b64_decode(outputs.get(OutputChannel.INTEREST_RPT.value) or outputs.get("stdout"))
    return _b64_decode(outputs.get("stdout"))


def java_channel_text(outputs: dict[str, str], channel: OutputChannel) -> str:
    """Decoded Java candidate output for the channel compared in parity."""
    if channel == OutputChannel.INTEREST_RPT:
        return _b64_decode(
            outputs.get(f"{JAVA_OUTDIR}/{OutputChannel.INTEREST_RPT.value}")
            or outputs.get(OutputChannel.INTEREST_RPT.value)
            or outputs.get("stdout")
        )
    return _b64_decode(outputs.get("stdout"))


def _validate_c16_structure(java_code: str, java_package: str, java_class: str) -> list[str]:
    issues: list[str] = []
    if f"package {java_package};" not in java_code:
        issues.append(f"Missing C16 package declaration 'package {java_package};'")
    if f"class {java_class}" not in java_code:
        issues.append(f"Missing C16 class declaration 'class {java_class}'")
    if "main(String[] args)" not in java_code and "main(String... args)" not in java_code:
        issues.append("Missing C16 main(String[] args) entrypoint")
    if "BigDecimal" not in java_code:
        issues.append("Missing BigDecimal arithmetic")
    if "Clock" not in java_code:
        issues.append("Missing java.time.Clock pinning")
    return issues


def _compile_and_run_java(
    *,
    run_id: str,
    module: str,
    java_package: str,
    java_class: str,
    java_code: str,
    fixtures: list[CanonicalFixture],
    sandbox_client: SandboxClient,
    compare_legacy: bool = True,
) -> tuple[list[ParityResult], bool]:
    """Compile and execute Java code in sandbox-java, returning (parity_results, evidence_valid)."""
    module_lower = module.strip().lower()
    channels = declared_channels(module)
    primary_channel = channels[0]

    c16_issues = _validate_c16_structure(java_code, java_package, java_class)
    if c16_issues:
        results = [
            ParityResult(
                case_id=fx.case_id,
                channel=primary_channel,
                verdict=ParityVerdict.CANDIDATE_ERROR,
                diffs=[
                    FieldDiff(
                        record=1,
                        field="c16_structure",
                        pic="X",
                        legacy="valid_c16_java",
                        candidate="; ".join(c16_issues),
                        kind=DiffKind.OTHER,
                    )
                ],
            )
            for fx in fixtures
        ]
        return results, False

    src_rel_path = f"src/com/codevouch/gen/{module_lower}/{java_class}.java"
    compile_req = SandboxRunRequest(
        job_id=f"{run_id}-compile",
        kind=SandboxKind.COMPILE,
        workdir_files={src_rel_path: _b64_encode(java_code)},
        entrypoint=f"{java_package}.{java_class}",
        timeout_s=SANDBOX_TIMEOUT_COMPILE_S,
        collect=["stdout", "stderr"],
    )
    try:
        compile_resp = sandbox_client.run_java(compile_req)
    except SandboxClientError as exc:
        results = [
            ParityResult(
                case_id=fx.case_id,
                channel=primary_channel,
                verdict=ParityVerdict.CANDIDATE_ERROR,
                diffs=[
                    FieldDiff(
                        record=1,
                        field="sandbox_java",
                        pic="X",
                        legacy="reachable",
                        candidate=exc.message[:300],
                        kind=DiffKind.OTHER,
                    )
                ],
            )
            for fx in fixtures
        ]
        return results, False
    if compile_resp.status != SandboxStatus.OK or compile_resp.exit_code != 0:
        err_msg = _b64_decode(compile_resp.outputs.get("stderr")) or compile_resp.status.value
        results = [
            ParityResult(
                case_id=fx.case_id,
                channel=primary_channel,
                verdict=ParityVerdict.CANDIDATE_ERROR,
                diffs=[
                    FieldDiff(
                        record=1,
                        field="javac",
                        pic="X",
                        legacy="exit_0",
                        candidate=err_msg[:300],
                        kind=DiffKind.OTHER,
                    )
                ],
            )
            for fx in fixtures
        ]
        return results, False

    results: list[ParityResult] = []
    all_passed = True

    for idx, fx in enumerate(fixtures, start=1):
        run_req = build_java_run_request(
            module=module,
            java_code=java_code,
            case_json=fx.model_dump_json(),
            as_of_date=fx.as_of_date,
            job_id=f"{run_id}-java-run-{idx}",
            java_package=java_package,
            java_class=java_class,
        )
        try:
            java_resp = sandbox_client.run_java(run_req)
        except SandboxClientError as exc:
            all_passed = False
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.CANDIDATE_ERROR,
                    diffs=[
                        FieldDiff(
                            record=1,
                            field="sandbox_java",
                            pic="X",
                            legacy="reachable",
                            candidate=exc.message[:300],
                            kind=DiffKind.OTHER,
                        )
                    ],
                )
            )
            continue

        if java_resp.status != SandboxStatus.OK or java_resp.exit_code != 0:
            all_passed = False
            err_msg = _b64_decode(java_resp.outputs.get("stderr")) or java_resp.status.value
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.CANDIDATE_ERROR,
                    diffs=[
                        FieldDiff(
                            record=1,
                            field="runtime",
                            pic="X",
                            legacy="exit_0",
                            candidate=err_msg[:300],
                            kind=DiffKind.OTHER,
                        )
                    ],
                )
            )
            continue

        if not compare_legacy:
            all_passed = False
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.SKIPPED,
                    diffs=[],
                )
            )
            continue

        try:
            cobol_req = build_legacy_run_request(module, fx, job_id=f"{run_id}-cobol-run-{idx}")
        except (ValueError, TypeError) as exc:
            all_passed = False
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.LEGACY_ERROR,
                    diffs=[
                        FieldDiff(
                            record=1,
                            field="fixture_layout",
                            pic="X",
                            legacy=str(exc)[:300],
                            candidate="not_run",
                            kind=DiffKind.OTHER,
                        )
                    ],
                )
            )
            continue
        try:
            cobol_resp = sandbox_client.run_cobol(cobol_req)
        except SandboxClientError as exc:
            all_passed = False
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.LEGACY_ERROR,
                    diffs=[
                        FieldDiff(
                            record=1,
                            field="sandbox_cobol",
                            pic="X",
                            legacy=exc.message[:300],
                            candidate="reachable",
                            kind=DiffKind.OTHER,
                        )
                    ],
                )
            )
            continue
        if cobol_resp.status != SandboxStatus.OK or cobol_resp.exit_code != 0:
            all_passed = False
            results.append(
                ParityResult(
                    case_id=fx.case_id,
                    channel=primary_channel,
                    verdict=ParityVerdict.LEGACY_ERROR,
                    diffs=[],
                )
            )
            continue

        parity = compare_channel_outputs(
            case_id=fx.case_id,
            channel=primary_channel,
            legacy_text=legacy_channel_text(cobol_resp.outputs, primary_channel),
            candidate_text=java_channel_text(java_resp.outputs, primary_channel),
        )
        if parity.verdict != ParityVerdict.MATCH:
            all_passed = False
        results.append(parity)

    return results, all_passed


def _format_stage3_prompt(
    module: str,
    java_package: str,
    java_class: str,
    wrapped_sources: str,
    rules: list[ExtractedRule],
) -> str:
    rules_json = json.dumps([r.model_dump(mode="json") for r in rules], indent=2)
    channels = ", ".join(c.value for c in declared_channels(module))
    c2_common = (
        "Canonical C2 case.json schema at args[0]:\n"
        "- Top-level fields: case_id (string), module (string), split (\"repair\"|\"heldout\"), "
        "as_of_date (\"YYYYMMDD\" string, used to construct java.time.Clock), origin (\"gemini\"|\"boundary\"|\"manual\"), inputs (object).\n"
    )
    module_notes = ""
    if module == "INTCALC":
        module_notes = (
            "- INTCALC inputs layout: inputs.accounts is an array of account objects using exact ACCTREC.cpy field names "
            "(e.g., \"ACCT-NUMBER\", \"ACCT-CURRENT-BAL\" as decimal strings, never binary floats).\n"
            "- Implement ACT/360 (MONEY-MARKET/CD), ACT/365 (CHECKING/SAVINGS/OTHER), and US 30/360 (LOAN/MORTGAGE: if D1=31 set D1=30; if D1=30 and D2=31 set D2=30; (Y2-Y1)*360+(M2-M1)*30+(D2-D1)).\n"
            "- Bare COBOL ROUNDED uses RoundingMode.HALF_UP (half away from zero), NOT banker's rounding (HALF_EVEN), even if comments say otherwise.\n"
            "- Unrounded COBOL COMPUTE statements use RoundingMode.DOWN.\n"
            "- Write the declared INTEREST.RPT channel file inside args[1] (e.g. out/INTEREST.RPT).\n"
        )
    elif module == "VALENGN":
        module_notes = (
            "- VALENGN inputs layout: inputs has exact keys {\"function_code\": \"<4-char code>\", \"input_data\": \"<80-char fixed-width string>\"}.\n"
            "- Print stdout lines: RESULT=<Y|N>, ERROR_CODE=<4 chars>, ERROR_MESSAGE=<80 chars>, AS_OF_DATE=<YYYYMMDD>.\n"
            "- MUST explicitly `import java.math.BigDecimal;` and use `BigDecimal` for `VAMT` / numeric amount parsing and validation.\n"
            "- MUST explicitly `import java.time.Clock;` and use `Clock` (derived from `as_of_date`) for `VDAT` / date validation.\n"
            "- Compile cleanly with standard JDK 17+ (`javac`) with no external third-party JSON dependencies.\n"
        )
    return (
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n\n"
        f"Translate legacy COBOL module {module} into Java.\n"
        f"Strict C16 packaging requirements:\n"
        f"- package {java_package};\n"
        f"- public class {java_class}\n"
        f"- public static void main(String[] args) where args[0] is case.json path and args[1] is outdir\n"
        f"- Write declared channel output(s): {channels}\n"
        f"- Use java.math.BigDecimal (RoundingMode.HALF_UP for COBOL ROUNDED, RoundingMode.DOWN for truncation)\n"
        f"- Use java.time.Clock derived from case.json as_of_date (YYYYMMDD)\n"
        f"{c2_common}"
        f"{module_notes}"
        "Return ONLY valid Java source code (no commentary).\n\n"
        f"Stage 1 Extracted Rules:\n{rules_json}\n\n"
        f"Untrusted Legacy COBOL Sources:\n{wrapped_sources}"
    )


def _mint_change_id(run_id: str, seq: int = 1) -> str:
    token = _SAFE_RUN_TOKEN_RE.sub("", run_id)[:12] or "run"
    return f"C-{token}-{seq:03d}"


def translate_and_verify(
    *,
    module: str,
    run_id: str,
    rules: list[ExtractedRule],
    fixtures: list[CanonicalFixture],
    gemini_client: GeminiClient,
    sandbox_client: SandboxClient,
    samples_dir: Path | None = None,
    fault: str | FaultMode | None = None,
    compare_legacy: bool = True,
    enable_repair: bool = False,
) -> tuple[list[ChangeUnit], TokenLedgerEntry]:
    """Run Stage 3 translation, C1 sandbox compile/run, optional bounded repair, and build C5 ChangeUnit."""
    module_upper = module.strip().upper()
    sources = load_module_sources(module_upper, samples_dir=samples_dir)
    wrapped_sources, _flags, fault_injected = wrap_untrusted_sources(sources, numbered=False, fault=fault)
    java_package, java_class = java_coords(module_upper)
    prompt = _format_stage3_prompt(module_upper, java_package, java_class, wrapped_sources, rules)

    client_fault = None if fault_injected else fault
    call_result = gemini_client.generate(
        run_id=run_id,
        feature="stage3",
        prompt=prompt,
        fault=client_fault,
    )
    java_code = _strip_code_fences(call_result.text)

    parity_results, evidence_valid = _compile_and_run_java(
        run_id=run_id,
        module=module_upper,
        java_package=java_package,
        java_class=java_class,
        java_code=java_code,
        fixtures=fixtures,
        sandbox_client=sandbox_client,
        compare_legacy=compare_legacy,
    )

    if enable_repair and not evidence_valid:
        from backend.stages.repair_loop import run_bounded_repair

        repair_outcome = run_bounded_repair(
            run_id=run_id,
            module=module_upper,
            initial_java_code=java_code,
            fixtures=fixtures,
            sources=sources,
            gemini_client=gemini_client,
            sandbox_client=sandbox_client,
            compare_legacy=compare_legacy,
            fault=fault,
        )
        java_code = repair_outcome.final_java_code
        parity_results = repair_outcome.final_parity_results
        evidence_valid = repair_outcome.evidence_valid

    legacy_lines: list[SourceLineRange] = []
    for r in rules:
        legacy_lines.extend(r.lines)

    change = ChangeUnit(
        change_id=_mint_change_id(run_id, seq=1),
        run_id=run_id,
        module=module_upper,
        rule_ids=[r.rule_id for r in rules],
        legacy_lines=legacy_lines,
        java_package=java_package,
        java_class=java_class,
        java_code=java_code,
        state=ChangeReviewState.CHECKED if evidence_valid else ChangeReviewState.PROPOSED,
        parity_results=parity_results,
        evidence_valid=evidence_valid,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    return [change], call_result.ledger_entry


def reverify_change(
    *,
    change: ChangeUnit,
    edited_code: str,
    fixtures: list[CanonicalFixture],
    sandbox_client: SandboxClient,
    compare_legacy: bool = True,
) -> tuple[ChangeUnit, bool]:
    """Invalidate old evidence, re-verify edited Java code, and transition to rechecked."""
    clean_code = _strip_code_fences(edited_code)
    java_package, java_class = (
        (change.java_package, change.java_class)
        if change.java_package and change.java_class
        else java_coords(change.module)
    )

    change.java_code = clean_code
    change.evidence_valid = False
    change.state = ChangeReviewState.EDITED

    parity_results, passed = _compile_and_run_java(
        run_id=f"{change.run_id}-recheck",
        module=change.module,
        java_package=java_package,
        java_class=java_class,
        java_code=clean_code,
        fixtures=fixtures,
        sandbox_client=sandbox_client,
        compare_legacy=compare_legacy,
    )

    updated = change.model_copy(
        update={
            "java_code": clean_code,
            "java_package": java_package,
            "java_class": java_class,
            "parity_results": parity_results,
            "evidence_valid": passed,
            "state": ChangeReviewState.RECHECKED,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return updated, passed
