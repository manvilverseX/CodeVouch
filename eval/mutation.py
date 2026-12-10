"""Mutation testing (C14): COBOL mutant patches and PIT on translated Java, with kill rate."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from backend.core.contracts import (
    SANDBOX_TIMEOUT_MUTATE_S,
    SANDBOX_TIMEOUT_RUN_S,
    CanonicalFixture,
    SandboxKind,
    SandboxRunRequest,
    SandboxStatus,
)
from backend.core.sandbox_client import SandboxClient
from eval.baselines import _git_sha

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
MUTANTS_DIR = REPO_ROOT / "eval" / "mutants"
DRIVER_PATH = REPO_ROOT / "eval" / "intcalc_driver.cbl"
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


def account_lines(case: CanonicalFixture) -> str:
    """Fixed-width records for intcalc_driver.cbl. Rejects values that would be cut off silently."""
    widths = (
        ("ACCT-NUMBER", 16),
        ("ACCT-TYPE", 2),
        ("ACCT-STATUS", 1),
        ("ACCT-CURRENT-BAL", 20),
        ("ACCT-INTEREST-RATE", 20),
        ("ACCT-OPEN-DATE", 8),
        ("ACCT-LAST-STMT-DATE", 8),
    )
    rows = []
    for account in case.inputs["accounts"]:
        row = ""
        for field, width in widths:
            value = str(account[field])
            if len(value) > width or "\n" in value:
                raise ValueError(f"{case.case_id}: {field}={value!r} does not fit {width} characters")
            row += value.ljust(width)
        rows.append(row)
    return "\n".join(rows) + "\n"


def apply_patch(source: str, patch: str) -> str:
    """Apply a unified diff to a temporary copy of INTCALC.cbl; the pinned sample is never touched."""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "INTCALC.cbl"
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
    """C1 request that loads the case's accounts through the stand-in driver and runs INTCALC."""
    files = {"INTCALCDRV.cbl": _b64(_lf(DRIVER_PATH)), "src/INTCALC.cbl": _b64(intcalc)}
    for name in ("ACCTREC.cpy", "DATEUTIL.cpy"):
        files[f"src/{name}"] = _b64(_lf(SAMPLES_DIR / name))
    files["intcalc_accounts.txt"] = _b64(account_lines(case))
    return SandboxRunRequest(
        job_id=f"intcalc-{case.case_id}",
        kind=SandboxKind.RUN,
        workdir_files=files,
        entrypoint="INTCALCDRV.cbl",
        env={"AS_OF_DATE": case.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=["stdout", "stderr", REPORT],
    )


def run_cobol_case(client: SandboxClient, intcalc: str, case: CanonicalFixture) -> tuple[SandboxStatus, str, str]:
    """Return (status, INTEREST.RPT text, stderr) for one case."""
    resp = client.run_cobol(intcalc_request(intcalc, case))
    return resp.status, _unb64(resp.outputs.get(REPORT, "")), _unb64(resp.outputs.get("stderr", ""))


def kill_rate(killed: int, tested: int) -> str | None:
    if not tested:
        return None
    return str((Decimal(killed) / Decimal(tested)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def baseline_reports(client: SandboxClient, cases: list[CanonicalFixture]) -> dict[str, str]:
    """Reports from the unmodified COBOL. Any failure here makes every kill meaningless, so raise."""
    source = _lf(SAMPLES_DIR / "INTCALC.cbl")
    expected = {}
    for case in cases:
        status, report, stderr = run_cobol_case(client, source, case)
        if status != SandboxStatus.OK or not report:
            raise RuntimeError(f"unmodified INTCALC failed on {case.case_id} ({status.value}): {stderr[:2000]}")
        expected[case.case_id] = report
    return expected


def run_cobol_mutation(
    client: SandboxClient,
    cases: list[CanonicalFixture],
    patches: list[Path],
    expected: dict[str, str],
) -> dict:
    source = _lf(SAMPLES_DIR / "INTCALC.cbl")
    mutants = []
    for patch in patches:
        mutated = apply_patch(source, patch.read_text(encoding="utf-8"))
        outcome, killed_by = "survived", None
        for case in cases:
            status, report, _ = run_cobol_case(client, mutated, case)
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


def build_parity_test(java_package: str, java_class: str) -> str:
    """JUnit 5 test PIT runs against each mutant: Java report must equal the COBOL report."""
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
            assertEquals(Files.readString(dir.resolve("expected.rpt")), Files.readString(out.resolve("{REPORT}")), dir.toString());
        }}
    }}
}}
"""


def parse_pit_xml(xml_text: str) -> dict:
    rows = ET.fromstring(xml_text).findall("mutation")
    killed = sum(r.get("detected") == "true" for r in rows)
    return {"killed": killed, "tested": len(rows), "kill_rate": kill_rate(killed, len(rows))}


def run_pit(
    client: SandboxClient,
    java_source: str,
    cases: list[CanonicalFixture],
    expected: dict[str, str],
) -> dict:
    package = re.search(r"^\s*package\s+([\w.]+)\s*;", java_source, re.MULTILINE)
    cls = re.search(r"public\s+(?:final\s+)?class\s+(\w+)", java_source)
    if not package or not cls:
        raise ValueError("Java source needs a package and a public class (C16)")
    pkg, name = package.group(1), cls.group(1)
    src_dir = "src/" + pkg.replace(".", "/")
    files = {
        f"{src_dir}/{name}.java": _b64(java_source),
        f"{src_dir}/ParityTest.java": _b64(build_parity_test(pkg, name)),
    }
    for case in cases:
        files[f"cases/{case.case_id}/case.json"] = _b64(case.model_dump_json())
        files[f"cases/{case.case_id}/expected.rpt"] = _b64(expected[case.case_id])
    resp = client.run_java(
        SandboxRunRequest(
            job_id=f"pit-{name}",
            kind=SandboxKind.MUTATE,
            workdir_files=files,
            entrypoint=f"{pkg}.{name}",
            # PIT leaves BigDecimal arithmetic alone unless asked; translations are built on it.
            args=["--targetTests", f"{pkg}.ParityTest", "--mutators", "DEFAULTS,EXPERIMENTAL_BIG_DECIMAL"],
            timeout_s=SANDBOX_TIMEOUT_MUTATE_S,
            collect=["stdout", "stderr", PIT_XML],
        )
    )
    if resp.status != SandboxStatus.OK or PIT_XML not in resp.outputs:
        log = _unb64(resp.outputs.get("stdout", "")) + _unb64(resp.outputs.get("stderr", ""))
        raise RuntimeError(f"PIT failed ({resp.status.value}): {log[-3000:]}")
    return parse_pit_xml(_unb64(resp.outputs[PIT_XML]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mutation testing for INTCALC")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--java", type=Path, help="translated Java file to also run through PIT")
    parser.add_argument("--cobol-url", default=os.getenv("SANDBOX_COBOL_URL", "http://localhost:9001"))
    parser.add_argument("--java-url", default=os.getenv("SANDBOX_JAVA_URL", "http://localhost:9002"))
    args = parser.parse_args(argv)

    mutants_dir = MUTANTS_DIR / "INTCALC"
    cases = load_cases(mutants_dir / "cases.json")
    client = SandboxClient(cobol_url=args.cobol_url, java_url=args.java_url)
    expected = baseline_reports(client, cases)

    record = {
        "kind": "mutation",
        "run_id": args.run_id,
        "commit_sha": _git_sha(),
        "module": "INTCALC",
        "cases": len(cases),
        "cobol": run_cobol_mutation(client, cases, sorted(mutants_dir.glob("M-*.patch")), expected),
    }
    if args.java:
        record["java"] = run_pit(client, args.java.read_text(encoding="utf-8"), cases, expected)

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    with (RUNS_DIR / f"{args.run_id}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
