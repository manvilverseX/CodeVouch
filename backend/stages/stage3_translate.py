"""Stage 3: COBOL-to-Java BigDecimal translation, C1 sandbox execution, C3 parity, and re-verification."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass, field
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
    FixtureSplit,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SandboxKind,
    SandboxRunRequest,
    SandboxStatus,
    SourceLineRange,
    TokenLedgerEntry,
)
from backend.core.case_json import CASE_JSON_HELPER_PATH, CASE_JSON_JAVA
from backend.core.gemini_client import GeminiClient
from backend.core.prompt_guard import UNTRUSTED_DATA_SYSTEM_RULE, wrap_untrusted_sources
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.sandboxes.gnucobol.intcalc_driver import build_intcalc_run_request
from backend.sandboxes.gnucobol.valengn_driver import build_valengn_run_request
from backend.sandboxes.semantic_diff import compare_interest_rpt
from backend.sandboxes.trace_mapper import annotate_parity_diffs_with_trace, normalize_trace_to_jsonl
from backend.stages.change_units import build_change_units, link_diff_to_java_unit
from backend.stages.stage1_rules import analyze_cobol_static_facts, format_static_pic_summary, load_module_sources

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
        driver_kv_re = re.compile(r"^(RESULT|ERROR_CODE|ERROR_MESSAGE|AS_OF_DATE)=(.*)$")
        for idx in range(max(len(leg_lines), len(cand_lines))):
            l_line = leg_lines[idx] if idx < len(leg_lines) else ""
            c_line = cand_lines[idx] if idx < len(cand_lines) else ""
            if l_line.strip() != c_line.strip():
                l_kv = driver_kv_re.match(l_line)
                c_kv = driver_kv_re.match(c_line)
                if l_kv:
                    field_label = l_kv.group(1)
                elif c_kv and idx == 0 and l_line.strip():
                    field_label = "DISPLAY"
                elif c_kv:
                    field_label = c_kv.group(1)
                elif "Full validation passed" in l_line or "Full validation passed" in c_line:
                    field_label = "DISPLAY"
                else:
                    field_label = "line"
                diffs.append(
                    FieldDiff(
                        record=idx + 1,
                        field=field_label,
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
            CASE_JSON_HELPER_PATH: _b64_encode(CASE_JSON_JAVA),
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


def _attribute_diffs_to_cobol_lines(
    parity: ParityResult,
    *,
    module: str,
    legacy_outputs: dict[str, str],
) -> ParityResult:
    """C4: attach the COBOL file:line of each divergent field's last write, from the legacy -ftrace.

    Best effort: when the trace is missing or a field cannot be attributed, the diff keeps the
    legacy_source the comparator gave it (usually None). It never changes the verdict.
    """
    raw_trace = _b64_decode(legacy_outputs.get("trace"))
    if not parity.diffs or not raw_trace.strip():
        return parity
    try:
        bundle = normalize_trace_to_jsonl(raw_trace, module=module, run_id="parity", case_id=parity.case_id)
        return annotate_parity_diffs_with_trace(parity, trace_records=bundle.records, module=module)
    except Exception:  # attribution is evidence enrichment only; parity must not fail because of it
        return parity


def compare_case_outputs(
    *,
    module: str,
    case_id: str,
    channel: OutputChannel,
    legacy_outputs: dict[str, str],
    candidate_outputs: dict[str, str],
) -> ParityResult:
    """C3 parity for one case, shared by Stage 3, the repair loop and held-out scoring of every arm.

    INTEREST.RPT is compared with the copybook-aware semantic_diff.compare_interest_rpt (field-level
    diffs with PIC and rounding/truncation/sign kind) and each diff is attributed to a COBOL line via
    the trace mapper. Other channels keep the existing comparison.
    """
    legacy_text = legacy_channel_text(legacy_outputs, channel)
    candidate_text = java_channel_text(candidate_outputs, channel)
    if channel == OutputChannel.INTEREST_RPT:
        parity = compare_interest_rpt(case_id=case_id, legacy=legacy_text, candidate=candidate_text)
        return _attribute_diffs_to_cobol_lines(parity, module=module, legacy_outputs=legacy_outputs)
    parity = compare_channel_outputs(
        case_id=case_id,
        channel=channel,
        legacy_text=legacy_text,
        candidate_text=candidate_text,
    )
    return _attribute_diffs_to_cobol_lines(parity, module=module, legacy_outputs=legacy_outputs)


# Only a SandboxClientError produces these diff fields: the runner could not be reached.
_SANDBOX_OUTAGE_FIELDS = frozenset({"sandbox_java", "sandbox_cobol"})


def raise_if_sandbox_unreachable(results: list[ParityResult]) -> None:
    """Stop on a sandbox outage: it says nothing about the Java, and must not spend repair attempts."""
    for result in results:
        for diff in result.diffs:
            if diff.field in _SANDBOX_OUTAGE_FIELDS:
                detail = diff.candidate if diff.field == "sandbox_java" else diff.legacy
                raise SandboxClientError(
                    code="SANDBOX_UNAVAILABLE",
                    message=f"{diff.field.replace('_', '-')} could not be reached: {detail}",
                    retryable=True,
                )


def has_repairable_failure(results: list[ParityResult]) -> bool:
    """True when editing the Java could help. A failed or skipped COBOL run is not the Java's fault."""
    return any(r.verdict in (ParityVerdict.MISMATCH, ParityVerdict.CANDIDATE_ERROR) for r in results)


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
        workdir_files={
            src_rel_path: _b64_encode(java_code),
            CASE_JSON_HELPER_PATH: _b64_encode(CASE_JSON_JAVA),
        },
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

        parity = compare_case_outputs(
            module=module,
            case_id=fx.case_id,
            channel=primary_channel,
            legacy_outputs=cobol_resp.outputs,
            candidate_outputs=java_resp.outputs,
        )
        if parity.verdict != ParityVerdict.MATCH:
            all_passed = False
        results.append(parity)

    return results, all_passed


def c16_translation_spec(module: str) -> str:
    """Shared C16 packaging + C2 case.json I/O contract given verbatim to every benchmark arm (B0, B1, B2).

    It states only interfaces and general COBOL language semantics that hold for any module
    (ROUNDED/truncation, BigDecimal, Clock). It deliberately carries no module business logic
    (day-count conventions, which comment is wrong, etc.): B2 may learn those only from its own
    evidence (Stage 1 rules and oracle diffs), and B0/B1 from the COBOL source, so the arms
    differ in feedback signal only (eval/PROTOCOL.md section 3).
    """
    module_upper = module.strip().upper()
    java_package, java_class = java_coords(module_upper)
    channels = ", ".join(c.value for c in declared_channels(module_upper))
    spec = (
        "Strict C16 packaging requirements:\n"
        f"- package {java_package};\n"
        f"- public class {java_class}\n"
        "- public static void main(String[] args) where args[0] is the case.json path and args[1] is an "
        "existing output directory\n"
        f"- Declared output channel(s): {channels}\n"
        "- Use java.math.BigDecimal for every monetary/numeric value (never float or double).\n"
        "- COBOL language semantics:\n"
        "  * Bare ROUNDED (no ROUNDED MODE clause) rounds half away from zero (RoundingMode.HALF_UP); COMPUTE/MOVE without ROUNDED truncates (RoundingMode.DOWN).\n"
        "  * Unsigned numeric fields (`PIC 9(n)` or `PIC 9(n)V9(m)` without `S`): COBOL drops the sign on assignment/COMPUTE, so storing a negative result into an unsigned `PIC 9(...)` field stores its absolute magnitude without a minus sign.\n"
        "  * A numeric edited picture without `+`, `-`, `CR`, or `DB` prints no sign when a negative value is moved to it; suppress negative signs when the target edited mask omits sign symbols.\n"
        f"  * WORKING-STORAGE persistence & uninitialized defaults: WORKING-STORAGE fields persist across all paragraphs within a single program run (instantiate `new {java_class}()` inside `main`, never mutable static state across `main()` calls). Numeric PIC 9(n) items without a VALUE clause default to 0 (PIC X(n) default to spaces). When one paragraph PERFORMs an internal helper directly (bypassing a different wrapper that sets a counter/length/flag), do NOT synthesize the missing assignment; if that control field is 0, a loop such as PERFORM VARYING idx FROM len BY -1 UNTIL idx < 1 executes 0 iterations.\n"
        "  * Follow executable COBOL statements literally (WORKING-STORAGE initial/VALUE defaults, MOVE/COMPUTE assignments, PERFORM boundaries, loop termination conditions, and MOVE mutations to WORKING-STORAGE/LINKAGE fields) rather than prose comments. Crucially, `MOVE <src> TO <target>` on an alphanumeric `PIC X(n)` field OVERWRITES the entire `n`-character target (left-justified and padded with trailing spaces to width `n` — NEVER preserve or concatenate old suffix characters from `<target>` beyond `<src>`'s length).\n"
        "  * Fixed-width DATA DIVISION numeric & string formatting (`STRING` / `DISPLAY` / `MOVE`) matching exact PIC, sign clause, USAGE (DISPLAY vs COMP-3), and output context: BEFORE generating any `DISPLAY`, `STRING`, or `MOVE` statement, check EVERY referenced identifier's exact `DATA DIVISION` `PIC` clause. Unsigned `PIC 9(n)` integer fields (e.g. `PIC 9(4)`, `PIC 9(5)`, etc.) used in `STRING ... DELIMITED BY SIZE` or `DISPLAY` MUST zero-pad on the left to full width `n` (using `String.format(\"%0\" + n + \"d\", val.intValueExact())`; e.g., `PIC 9(4)` holding `42` formats as `\"0042\"`, `PIC 9(5)` formats as `\"00042\"` — NEVER emit unpadded digits when COBOL specifies `PIC 9(n)`). Signed/implied-decimal (`S9(...)V9(m)`) COMP-3 items follow their decimal/edited mask rules rather than a blanket integer-padding rule.\n"
        "  * COBOL report & edited-PIC layouts (`01` groups with `FILLER` and edited masks like `$$$,$$$,$$$,$$9.99-`, `$$$,$$$,$$$,$$$,$$9.99-`, `Z9.999999`, `ZZ,ZZ9`, `ALL \"=\"`): count EVERY character of an edited PIC mask literally (`$`, `,`, `9`/`Z`, `.`, trailing `-`)—e.g. `$$$,$$$,$$$,$$9.99-` is 19 characters wide and `$$$,$$$,$$$,$$$,$$9.99-` is 23 characters wide. Right-align floating `$` immediately adjacent to the first digit with trailing space for positive or `-` for negative (NEVER clip leading `$` or integer digits via wrong `substring(len - 16)` width guesses) and preserve every `FILLER` width including column-1 `FILLER PIC X(1) VALUE SPACES` on every header/separator/detail/total line plus all exact `VALUE` header literals verbatim (every title, column header, `ALL \"=\"`, and `ALL \"-\"` record in order).\n"
        "- Mandatory java.time.Clock pinning: import java.time.Clock, java.time.Instant, java.time.LocalDate, java.time.ZoneOffset, java.time.format.DateTimeFormatter and construct a Clock field/variable from case.json as_of_date (YYYYMMDD), e.g., `Clock clock = Clock.fixed(LocalDate.parse(asOfDate, DateTimeFormatter.BASIC_ISO_DATE).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);`, reading current date via `LocalDate.now(clock)` wherever COBOL uses FUNCTION CURRENT-DATE.\n"
        "- Compile with standard JDK 17 javac; no third-party libraries.\n"
        "- COBOL traceability markers: directly above EVERY Java method that implements COBOL paragraph logic, place one single-line comment: `// @cobol PARAGRAPH-NAME` (or comma-separated `// @cobol PARA-1, PARA-2`). Give paragraph names only, never line numbers.\n"
        "- A shared zero-dependency helper com.codevouch.gen.CaseJson is bundled at compile and run time:\n"
        "  import com.codevouch.gen.CaseJson;\n"
        "  Map<String, Object> root = CaseJson.parseFile(Path.of(args[0])); // wraps IOException in UncheckedIOException; main(String[] args) needs no throws IOException\n"
        "  String asOfDate = CaseJson.getString(root, \"as_of_date\", \"\");\n"
        "  Map<String, Object> inputs = CaseJson.getObject(root, \"inputs\");\n"
        "  // Use CaseJson.getString(inputs, key, \"\") and CaseJson.getArray(inputs, \"accounts\"); spaces and numeric strings are preserved verbatim.\n"
        "Canonical C2 case.json schema at args[0]:\n"
        "- Top-level fields: case_id (string), module (string), split (\"repair\"|\"heldout\"), "
        "as_of_date (\"YYYYMMDD\" string), origin (\"gemini\"|\"boundary\"|\"manual\"), inputs (object).\n"
    )
    if module_upper == "INTCALC":
        spec += (
            "- INTCALC inputs: inputs.accounts is an array of objects keyed by exact ACCTREC.cpy field names "
            "(\"ACCT-NUMBER\", \"ACCT-TYPE\", \"ACCT-STATUS\", \"ACCT-CURRENT-BAL\", \"ACCT-INTEREST-RATE\", "
            "\"ACCT-OPEN-DATE\", \"ACCT-LAST-STMT-DATE\", ...). Numbers are decimal strings; dates are "
            "\"YYYYMMDD\" strings (\"00000000\" when absent). Absent ACCTREC fields default as INITIALIZE would.\n"
            "- The accounts stand in for the indexed ACCTMAST.DAT file, read in ascending ACCT-NUMBER order.\n"
            "- Write INTEREST.RPT into args[1] (args[1]/INTEREST.RPT) with the same record layout COBOL writes.\n"
        )
    elif module_upper == "VALENGN":
        spec += (
            "- VALENGN inputs: exact keys {\"function_code\": \"<4-char code>\", \"input_data\": \"<80-char "
            "fixed-width string>\"}, the LINKAGE parameters the subprogram receives.\n"
            "- Print to stdout one line each: RESULT=<LS-RESULT-CODE>, ERROR_CODE=<LS-ERROR-CODE>, "
            "ERROR_MESSAGE=<LS-ERROR-MESSAGE>, AS_OF_DATE=<YYYYMMDD>, preceded by any DISPLAY output COBOL produces.\n"
        )
    return spec


@dataclass
class Stage3Outcome:
    """Full Stage 3 execution output including repair telemetry and prompt artifacts."""

    changes: list[ChangeUnit]
    ledger_entry: TokenLedgerEntry
    repair_attempts: int = 0
    rollbacks: int = 0
    repair_status: str = "passed_first_time"
    repair_ledger_entries: list[TokenLedgerEntry] = field(default_factory=list)
    attempt_logs: list[Any] = field(default_factory=list)
    stage3_prompt: str = ""
    initial_java_code: str = ""
    repair_prompts: list[str] = field(default_factory=list)
    java_code: str = ""
    unlinked_rule_ids: list[str] = field(default_factory=list)


def _format_stage3_prompt(
    module: str,
    java_package: str,
    java_class: str,
    wrapped_sources: str,
    rules: list[ExtractedRule],
    stage2_context: str = "",
    pic_summary: str = "",
) -> str:
    rules_json = json.dumps([r.model_dump(mode="json") for r in rules], indent=2)
    pic_section = f"{pic_summary.strip()}\n\n" if pic_summary.strip() else ""
    stage2_section = (
        f"Stage 2 Counterexamples & Trace Context:\n{stage2_context.strip()}\n\n"
        if stage2_context.strip()
        else ""
    )
    return (
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n\n"
        f"Translate legacy COBOL module {module} into Java.\n"
        f"{c16_translation_spec(module)}"
        "Return ONLY valid Java source code (no commentary).\n\n"
        f"{pic_section}"
        f"Stage 1 Extracted Rules:\n{rules_json}\n\n"
        f"{stage2_section}"
        f"Untrusted Legacy COBOL Sources:\n{wrapped_sources}"
    )


def partition_fixtures(
    fixtures: list[CanonicalFixture],
) -> tuple[list[CanonicalFixture], list[CanonicalFixture]]:
    """C15: split fixtures into (repair, heldout) by their `split`, keeping input order."""
    repair = [fx for fx in fixtures if fx.split == FixtureSplit.REPAIR]
    heldout = [fx for fx in fixtures if fx.split == FixtureSplit.HELDOUT]
    return repair, heldout


def _mint_change_id(run_id: str, seq: int = 1) -> str:
    token = _SAFE_RUN_TOKEN_RE.sub("", run_id)[:12] or "run"
    return f"C-{token}-{seq:03d}"


def translate_and_verify_detailed(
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
    fixtures_dir: Path | None = None,
    split_manifest: Any | None = None,
    stage2_context: str = "",
) -> Stage3Outcome:
    """Run Stage 3 translation, C1 sandbox compile/run, optional bounded repair, and return full telemetry."""
    module_upper = module.strip().upper()
    sources = load_module_sources(module_upper, samples_dir=samples_dir)
    pic_summary = format_static_pic_summary(analyze_cobol_static_facts(sources), sources=sources)
    wrapped_sources, _flags, fault_injected = wrap_untrusted_sources(sources, numbered=False, fault=fault)
    java_package, java_class = java_coords(module_upper)
    prompt = _format_stage3_prompt(
        module_upper,
        java_package,
        java_class,
        wrapped_sources,
        rules,
        stage2_context=stage2_context,
        pic_summary=pic_summary,
    )

    client_fault = None if fault_injected else fault
    call_result = gemini_client.generate(
        run_id=run_id,
        feature="stage3",
        prompt=prompt,
        fault=client_fault,
    )
    initial_java_code = _strip_code_fences(call_result.text)
    java_code = initial_java_code

    # C15: repair-split cases drive verification and the bounded repair loop; held-out cases are
    # run once, on the final Java, after repair has finished. They never reach a repair prompt.
    repair_fixtures, heldout_fixtures = partition_fixtures(fixtures)

    parity_results: list[ParityResult] = []
    repair_ok = True
    repair_attempts = 0
    rollbacks = 0
    repair_status = "passed_first_time" if repair_fixtures else "no_repair_fixtures"
    repair_ledger_entries: list[TokenLedgerEntry] = []
    attempt_logs: list[Any] = []
    repair_prompts: list[str] = []

    if repair_fixtures:
        parity_results, repair_ok = _compile_and_run_java(
            run_id=run_id,
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            java_code=java_code,
            fixtures=repair_fixtures,
            sandbox_client=sandbox_client,
            compare_legacy=compare_legacy,
        )

        raise_if_sandbox_unreachable(parity_results)

        if not repair_ok:
            if not has_repairable_failure(parity_results):
                repair_status = "not_repairable"
            elif enable_repair:
                from backend.stages.repair_loop import run_bounded_repair

                repair_outcome = run_bounded_repair(
                    run_id=run_id,
                    module=module_upper,
                    initial_java_code=java_code,
                    fixtures=repair_fixtures,
                    sources=sources,
                    gemini_client=gemini_client,
                    sandbox_client=sandbox_client,
                    compare_legacy=compare_legacy,
                    fault=fault,
                    fixtures_dir=fixtures_dir,
                    split_manifest=split_manifest,
                    stage2_context=stage2_context,
                    initial_parity_results=parity_results,
                )
                java_code = repair_outcome.final_java_code
                parity_results = repair_outcome.final_parity_results
                repair_ok = repair_outcome.evidence_valid
                repair_attempts = repair_outcome.attempts
                rollbacks = repair_outcome.rollbacks
                repair_status = repair_outcome.status
                repair_ledger_entries = list(repair_outcome.ledger_entries)
                attempt_logs = list(repair_outcome.attempt_logs)
                repair_prompts = list(repair_outcome.repair_prompts)
            else:
                repair_status = "repair_disabled"

    heldout_ok = True
    if heldout_fixtures:
        heldout_results, heldout_ok = _compile_and_run_java(
            run_id=f"{run_id}-heldout",
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            java_code=java_code,
            fixtures=heldout_fixtures,
            sandbox_client=sandbox_client,
            compare_legacy=compare_legacy,
        )
        parity_results = parity_results + heldout_results

    evidence_valid = bool(fixtures) and repair_ok and heldout_ok

    cobol_file = f"{module_upper}.cbl"
    cobol_source = sources.get(cobol_file, "")
    updated_at = datetime.now(timezone.utc).isoformat()
    changes, unlinked_rule_ids = build_change_units(
        run_id=run_id,
        module=module_upper,
        java_package=java_package,
        java_class=java_class,
        java_code=java_code,
        cobol_source=cobol_source,
        cobol_file=cobol_file,
        rules=rules,
        parity_results=parity_results,
        evidence_valid=evidence_valid,
        updated_at=updated_at,
    )
    if changes:
        linked_parity = [
            p.model_copy(update={"diffs": [link_diff_to_java_unit(d, changes) for d in p.diffs]})
            for p in parity_results
        ]
        changes = [c.model_copy(update={"parity_results": linked_parity}) for c in changes]

    return Stage3Outcome(
        changes=changes,
        ledger_entry=call_result.ledger_entry,
        repair_attempts=repair_attempts,
        rollbacks=rollbacks,
        repair_status=repair_status,
        repair_ledger_entries=repair_ledger_entries,
        attempt_logs=attempt_logs,
        stage3_prompt=prompt,
        initial_java_code=initial_java_code,
        repair_prompts=repair_prompts,
        java_code=java_code,
        unlinked_rule_ids=unlinked_rule_ids,
    )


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
    fixtures_dir: Path | None = None,
    stage2_context: str = "",
) -> tuple[list[ChangeUnit], TokenLedgerEntry]:
    """Run Stage 3 translation, C1 sandbox compile/run, optional bounded repair, and build C5 ChangeUnit.

    `fixtures_dir` locates the frozen fixtures/<MODULE>/split.json the repair loop checks (C15).
    """
    outcome = translate_and_verify_detailed(
        module=module,
        run_id=run_id,
        rules=rules,
        fixtures=fixtures,
        gemini_client=gemini_client,
        sandbox_client=sandbox_client,
        samples_dir=samples_dir,
        fault=fault,
        compare_legacy=compare_legacy,
        enable_repair=enable_repair,
        fixtures_dir=fixtures_dir,
        stage2_context=stage2_context,
    )
    return outcome.changes, outcome.ledger_entry


def reverify_change(
    *,
    change: ChangeUnit,
    edited_code: str,
    fixtures: list[CanonicalFixture],
    sandbox_client: SandboxClient,
    compare_legacy: bool = True,
) -> tuple[ChangeUnit, bool]:
    """Invalidate old evidence, re-verify edited Java code, and transition to rechecked.

    The given change is never modified, so a sandbox outage (SandboxClientError) leaves the saved
    code and its evidence exactly as they were.
    """
    clean_code = _strip_code_fences(edited_code)
    java_package, java_class = (
        (change.java_package, change.java_class)
        if change.java_package and change.java_class
        else java_coords(change.module)
    )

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
    raise_if_sandbox_unreachable(parity_results)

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
