"""Mutation testing (C14): COBOL mutant patches and PIT on translated Java, with kill rate."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from backend.core.contracts import (
    SANDBOX_TIMEOUT_MUTATE_S,
    CanonicalFixture,
    SandboxKind,
    SandboxRunRequest,
    SandboxStatus,
)
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.gnucobol.intcalc_driver import build_intcalc_run_request
from backend.sandboxes.gnucobol.valengn_driver import build_valengn_run_request
from eval.baselines import _git_sha

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
MUTANTS_DIR = REPO_ROOT / "eval" / "mutants"
RUNS_DIR = REPO_ROOT / "reports" / "runs"
REPORT = "INTEREST.RPT"
PIT_XML = "pit-report/mutations.xml"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _unb64(raw: str) -> str:
    return base64.b64decode(raw).decode("utf-8", errors="replace")


def _lf(path: Path) -> str:
    # Checkouts on Windows are CRLF, Linux is LF; patches and the sandbox use LF.
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def load_cases(path: Path) -> list[CanonicalFixture]:
    return [CanonicalFixture.model_validate(c) for c in json.loads(path.read_text(encoding="utf-8"))]


def _apply_unified_diff_python(source: str, patch: str) -> str:
    """Minimal unified-diff applier used when git binary is absent inside minimal Docker images."""
    lines = source.splitlines(keepends=True)
    patch_lines = patch.replace("\r\n", "\n").splitlines(keepends=True)
    idx = 0
    offset = 0
    while idx < len(patch_lines):
        ln = patch_lines[idx]
        if not ln.startswith("@@ "):
            idx += 1
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", ln)
        if not m:
            raise ValueError(f"Malformed hunk header: {ln!r}")
        orig_start = int(m.group(1)) - 1 + offset
        pos = orig_start
        idx += 1
        new_chunk: list[str] = []
        removed = 0
        while idx < len(patch_lines) and not patch_lines[idx].startswith(("@@ ", "--- ", "+++ ")):
            hlen = patch_lines[idx]
            if hlen.startswith("\\"):
                idx += 1
                continue
            tag, body = hlen[:1], hlen[1:]
            if tag == " ":
                if pos >= len(lines) or lines[pos].rstrip("\r\n") != body.rstrip("\r\n"):
                    raise ValueError("Unified diff context mismatch")
                new_chunk.append(lines[pos])
                pos += 1
                removed += 1
            elif tag == "-":
                if pos >= len(lines) or lines[pos].rstrip("\r\n") != body.rstrip("\r\n"):
                    raise ValueError("Unified diff deletion mismatch")
                pos += 1
                removed += 1
            elif tag == "+":
                new_chunk.append(body)
            idx += 1
        lines[orig_start : orig_start + removed] = new_chunk
        offset += len(new_chunk) - removed
    return "".join(lines)


def apply_patch(source: str, patch: str, *, filename: str = "INTCALC.cbl") -> str:
    """Apply a unified diff to a temporary copy of <MODULE>.cbl; the pinned sample is never touched."""
    if shutil.which("git") is None:
        result = _apply_unified_diff_python(source, patch)
        if result == source:
            raise ValueError("patch produced no change")
        return result
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / filename
        target.write_bytes(source.encode("utf-8"))
        (Path(tmp) / "m.patch").write_bytes(patch.replace("\r\n", "\n").encode("utf-8"))
        # GIT_CEILING_DIRECTORIES stops git from treating the temp copy as part of an outer repo.
        done = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "apply", "m.patch"],
            cwd=tmp,
            capture_output=True,
            text=True,
            env={**os.environ, "GIT_CEILING_DIRECTORIES": str(Path(tmp).parent)},
        )
        result = target.read_bytes().decode("utf-8")
    if done.returncode != 0 or result == source:
        raise ValueError(f"patch did not apply: {done.stderr.strip()}")
    return result


def intcalc_request(intcalc: str, case: CanonicalFixture) -> SandboxRunRequest:
    """C1 request that runs INTCALC source text (pinned or a mutated copy) on one case.

    Uses the same ACCTREC-validated loader as Stage 3, held-out scoring and the R4 check
    (backend/sandboxes/gnucobol/intcalc_driver.py), so every INTCALC number has one oracle.
    """
    return build_intcalc_run_request(
        case.model_dump(mode="json"),
        samples_dir=SAMPLES_DIR,
        job_id=f"intcalc-{case.case_id}",
        intcalc_source=intcalc,
    )


def valengn_request(valengn: str, case: CanonicalFixture) -> SandboxRunRequest:
    """C1 request that runs VALENGN source text (pinned or a mutated copy) on one case."""
    return build_valengn_run_request(
        case.model_dump(mode="json"),
        samples_dir=SAMPLES_DIR,
        job_id=f"valengn-{case.case_id}",
        valengn_source=valengn,
    )


def run_cobol_case(
    client: SandboxClient,
    cobol_src: str,
    case: CanonicalFixture,
    *,
    module: str = "INTCALC",
) -> tuple[SandboxStatus, str, str]:
    """Return (status, primary channel output, stderr) for one case."""
    module_upper = module.strip().upper()
    if module_upper == "VALENGN":
        resp = client.run_cobol(valengn_request(cobol_src, case))
        return resp.status, _unb64(resp.outputs.get("stdout", "")), _unb64(resp.outputs.get("stderr", ""))
    resp = client.run_cobol(intcalc_request(cobol_src, case))
    return resp.status, _unb64(resp.outputs.get(REPORT, "")), _unb64(resp.outputs.get("stderr", ""))


def kill_rate(killed: int, tested: int) -> str | None:
    if not tested:
        return None
    return str((Decimal(killed) / Decimal(tested)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def baseline_reports(client: SandboxClient, cases: list[CanonicalFixture], *, module: str = "INTCALC") -> dict[str, str]:
    """Reports/stdout from the unmodified COBOL. Any failure here makes every kill meaningless, so raise."""
    module_upper = module.strip().upper()
    source = _lf(SAMPLES_DIR / f"{module_upper}.cbl")
    expected = {}
    for case in cases:
        status, report, stderr = run_cobol_case(client, source, case, module=module_upper)
        if status != SandboxStatus.OK or not report:
            raise RuntimeError(f"unmodified {module_upper} failed on {case.case_id} ({status.value}): {stderr[:2000]}")
        expected[case.case_id] = report
    return expected


def run_cobol_mutation(
    client: SandboxClient,
    cases: list[CanonicalFixture],
    patches: list[Path],
    expected: dict[str, str],
    *,
    module: str = "INTCALC",
) -> dict:
    module_upper = module.strip().upper()
    filename = f"{module_upper}.cbl"
    source = _lf(SAMPLES_DIR / filename)
    mutants = []
    for patch in patches:
        patch_text = patch.read_text(encoding="utf-8")
        mutated = (
            apply_patch(source, patch_text)
            if module_upper == "INTCALC"
            else apply_patch(source, patch_text, filename=filename)
        )
        outcome, killed_by = "survived", None
        for case in cases:
            if module_upper == "INTCALC":
                status, report, _ = run_cobol_case(client, mutated, case)
            else:
                status, report, _ = run_cobol_case(client, mutated, case, module=module_upper)
            if status == SandboxStatus.COMPILE_ERROR:
                outcome = "invalid"  # a mutant that does not compile says nothing about the tests
                break
            if status != SandboxStatus.OK or report != expected[case.case_id]:
                outcome, killed_by = "killed", case.case_id
                break
        mutants.append({"mutant": patch.stem, "outcome": outcome, "killed_by": killed_by})
    killed = sum(m["outcome"] == "killed" for m in mutants)
    invalid = sum(m["outcome"] == "invalid" for m in mutants)
    tested = len(mutants) - invalid
    return {
        "killed": killed,
        "tested": tested,
        "invalid": invalid,
        "kill_rate": kill_rate(killed, tested),
        "mutants": mutants,
    }


def build_parity_test(java_package: str, java_class: str, *, expected_channel: str = REPORT) -> str:
    """JUnit 5 test PIT runs against each mutant: Java output must equal the COBOL oracle."""
    if expected_channel == "stdout":
        return f"""package {java_package};

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

public class ParityTest {{
    @Test
    void matchesCobolOutputs() throws Exception {{
        List<Path> dirs;
        try (var s = Files.list(Path.of("cases"))) {{
            dirs = s.sorted().toList();
        }}
        PrintStream origOut = System.out;
        for (Path dir : dirs) {{
            Path out = Files.createTempDirectory("out");
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            System.setOut(new PrintStream(buf, true, StandardCharsets.UTF_8));
            try {{
                {java_class}.main(new String[] {{dir.resolve("case.json").toString(), out.toString()}});
            }} finally {{
                System.setOut(origOut);
            }}
            String actual = buf.toString(StandardCharsets.UTF_8).replace("\\r\\n", "\\n")
                .lines().map(String::stripTrailing)
                .collect(java.util.stream.Collectors.joining("\\n")).stripTrailing();
            String exp = Files.readString(dir.resolve("expected.out")).replace("\\r\\n", "\\n")
                .lines().map(String::stripTrailing)
                .collect(java.util.stream.Collectors.joining("\\n")).stripTrailing();
            assertEquals(exp, actual, dir.toString());
        }}
    }}
}}
"""
    return f"""package {java_package};

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

public class ParityTest {{
    @Test
    void matchesCobolReports() throws Exception {{
        List<Path> dirs;
        try (var s = Files.list(Path.of("cases"))) {{
            dirs = s.sorted().toList();
        }}
        for (Path dir : dirs) {{
            Path out = Files.createTempDirectory("out");
            {java_class}.main(new String[] {{dir.resolve("case.json").toString(), out.toString()}});
            String exp = Files.readString(dir.resolve("expected.rpt")).replace("\\r\\n", "\\n")
                .lines()
                .map(s -> s.trim().replaceAll("[ \\\\t]+", " ").replaceAll("(?<=\\\\d)%", "").replaceAll("(?<!\\\\d)\\\\.(?=\\\\d)", "0."))
                .filter(s -> !s.isEmpty())
                .collect(java.util.stream.Collectors.joining("\\n"));
            String act = Files.readString(out.resolve("{REPORT}")).replace("\\r\\n", "\\n")
                .lines()
                .map(s -> s.trim().replaceAll("[ \\\\t]+", " ").replaceAll("(?<=\\\\d)%", "").replaceAll("(?<!\\\\d)\\\\.(?=\\\\d)", "0."))
                .filter(s -> !s.isEmpty())
                .collect(java.util.stream.Collectors.joining("\\n"));
            assertEquals(exp, act, dir.toString());
        }}
    }}
}}
"""


def parse_pit_xml(xml_text: str) -> dict:
    rows = ET.fromstring(xml_text).findall("mutation")
    killed = sum(r.get("detected") == "true" for r in rows)
    return {"killed": killed, "tested": len(rows), "kill_rate": kill_rate(killed, len(rows))}


def parse_pit_xml_detailed(xml_text: str) -> dict:
    from collections import Counter

    rows = ET.fromstring(xml_text).findall("mutation")
    base = parse_pit_xml(xml_text)
    statuses = Counter((r.get("status") or "UNKNOWN").upper() for r in rows)
    return {
        **base,
        "survived": statuses.get("SURVIVED", 0),
        "no_coverage": statuses.get("NO_COVERAGE", 0),
        "timed_out": statuses.get("TIMED_OUT", 0),
        "execution_errors": (
            statuses.get("MEMORY_ERROR", 0)
            + statuses.get("RUN_ERROR", 0)
            + statuses.get("NON_VIABLE", 0)
        ),
        "equivalent_mutants_note": "PIT does not automatically distinguish equivalent mutants (counted within survived/no_coverage).",
        "status_counts": dict(sorted(statuses.items())),
    }


def run_pit(
    client: SandboxClient,
    java_source: str,
    cases: list[CanonicalFixture],
    expected: dict[str, str],
    *,
    module: str = "INTCALC",
    raw_out_dir: Path | None = None,
) -> dict:
    from backend.core.case_json import CASE_JSON_HELPER_PATH, CASE_JSON_JAVA

    module_upper = module.strip().upper()
    expected_channel = "stdout" if module_upper == "VALENGN" else REPORT
    expected_file = "expected.out" if expected_channel == "stdout" else "expected.rpt"
    package = re.search(r"^\s*package\s+([\w.]+)\s*;", java_source, re.MULTILINE)
    cls = re.search(r"public\s+(?:final\s+)?class\s+(\w+)", java_source)
    if not package or not cls:
        raise ValueError("Java source needs a package and a public class (C16)")
    pkg, name = package.group(1), cls.group(1)
    src_dir = "src/" + pkg.replace(".", "/")
    files = {
        f"{src_dir}/{name}.java": _b64(java_source),
        CASE_JSON_HELPER_PATH: _b64(CASE_JSON_JAVA),
        f"{src_dir}/ParityTest.java": _b64(build_parity_test(pkg, name, expected_channel=expected_channel)),
    }
    for case in cases:
        files[f"cases/{case.case_id}/case.json"] = _b64(case.model_dump_json())
        files[f"cases/{case.case_id}/{expected_file}"] = _b64(expected[case.case_id])
    pit_args = ["--targetTests", f"{pkg}.ParityTest", "--mutators", "DEFAULTS,EXPERIMENTAL_BIG_DECIMAL"]
    resp = client.run_java(
        SandboxRunRequest(
            job_id=f"pit-{name}",
            kind=SandboxKind.MUTATE,
            workdir_files=files,
            entrypoint=f"{pkg}.{name}",
            # PIT leaves BigDecimal arithmetic alone unless asked; translations are built on it.
            args=pit_args,
            timeout_s=SANDBOX_TIMEOUT_MUTATE_S,
            collect=["stdout", "stderr", PIT_XML],
        )
    )
    if resp.status != SandboxStatus.OK or PIT_XML not in resp.outputs:
        log = _unb64(resp.outputs.get("stdout", "")) + _unb64(resp.outputs.get("stderr", ""))
        raise RuntimeError(f"PIT failed ({resp.status.value}): {log[-3000:]}")
    raw_xml = _unb64(resp.outputs[PIT_XML])
    if raw_out_dir is not None:
        raw_out_dir.mkdir(parents=True, exist_ok=True)
        (raw_out_dir / "mutations.xml").write_text(raw_xml, encoding="utf-8")
        (raw_out_dir / "pit_config.json").write_text(
            json.dumps(
                {
                    "module": module_upper,
                    "entrypoint": f"{pkg}.{name}",
                    "args": pit_args,
                    "cases": len(cases),
                    "expected_channel": expected_channel,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    summary = parse_pit_xml_detailed(raw_xml)
    summary["mutators"] = "DEFAULTS,EXPERIMENTAL_BIG_DECIMAL"
    summary["target_class"] = f"{pkg}.{name}"
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mutation testing for INTCALC or VALENGN")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--module", default="INTCALC", choices=["INTCALC", "VALENGN"])
    parser.add_argument("--java", type=Path, help="translated Java file to also run through PIT")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR, help="directory to write mutation JSONL")
    parser.add_argument("--cobol-url", default=os.getenv("SANDBOX_COBOL_URL", "http://localhost:9001"))
    parser.add_argument("--java-url", default=os.getenv("SANDBOX_JAVA_URL", "http://localhost:9002"))
    args = parser.parse_args(argv)

    module_upper = args.module.strip().upper()
    mutants_dir = MUTANTS_DIR / module_upper
    cases = load_cases(mutants_dir / "cases.json")
    client = SandboxClient(cobol_url=args.cobol_url, java_url=args.java_url)
    expected = baseline_reports(client, cases, module=module_upper)

    record = {
        "kind": "mutation",
        "run_id": args.run_id,
        "commit_sha": _git_sha(),
        "module": module_upper,
        "cases": len(cases),
        "cobol": run_cobol_mutation(
            client,
            cases,
            sorted(mutants_dir.glob("M-*.patch")),
            expected,
            module=module_upper,
        ),
    }
    out_dir = Path(args.runs_dir)
    if args.java:
        record["java"] = run_pit(
            client,
            args.java.read_text(encoding="utf-8"),
            cases,
            expected,
            module=module_upper,
            raw_out_dir=out_dir / f"pit_{args.run_id}",
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / f"{args.run_id}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
