"""Focused tests for INTCALC loader & ACCTMAST.DAT generator (Deliverable A)."""

from __future__ import annotations

import base64
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from backend.core.contracts import SandboxKind, SandboxRunResponse, SandboxStatus
from backend.sandboxes.copybook_parser import decode_comp3, decode_record, load_standard_copybooks
from backend.sandboxes.gnucobol import runner as cobol_runner
from backend.sandboxes.gnucobol.intcalc_driver import (
    DRIVER_FILENAME,
    INPUT_FILENAME,
    SAMPLES_REL_INCLUDE,
    build_intcalc_compile_request,
    build_intcalc_run_request,
    encode_acctrec_binary,
    format_intcalc_loader_records,
    load_intcalc_case,
)


def _valid_single_case() -> dict:
    return {
        "case_id": "INTCALC-0001",
        "module": "INTCALC",
        "split": "repair",
        "as_of_date": "20260329",
        "origin": "manual",
        "inputs": {
            "accounts": [
                {
                    "ACCT-NUMBER": "BNKA000100000011",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "12345.67",
                    "ACCT-INTEREST-RATE": "0.048500",
                    "ACCT-OPEN-DATE": "20250101",
                    "ACCT-LAST-STMT-DATE": "20260228",
                }
            ]
        },
    }


def test_single_and_multi_account_comp3_and_binary_record_integrity() -> None:
    books = load_standard_copybooks()
    acct_copy = books["ACCTREC.cpy"]
    record_def = acct_copy.records[0]

    case = load_intcalc_case(
        {
            "case_id": "INTCALC-MULTI-01",
            "module": "INTCALC",
            "split": "repair",
            "as_of_date": "20260331",
            "origin": "boundary",
            "inputs": {
                "accounts": [
                    {
                        "ACCT-NUMBER": "0000000000000001",
                        "ACCT-TYPE": "CH",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "12345.67",
                        "ACCT-INTEREST-RATE": "0.048500",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "20260228",
                    },
                    {
                        "ACCT-NUMBER": "0000000000000002",
                        "ACCT-TYPE": "LN",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "-250.50",
                        "ACCT-INTEREST-RATE": "0.067500",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "20260131",
                    },
                    {
                        "ACCT-NUMBER": "0000000000000003",
                        "ACCT-TYPE": "SV",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "0.00",
                        "ACCT-INTEREST-RATE": "0.000000",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "00000000",
                    },
                ]
            },
        }
    )

    lines = format_intcalc_loader_records(case, acctrec=acct_copy).splitlines()
    assert len(lines) == 3
    # Verify exact fixed width: 16 + 2 + 1 + 16 + 10 + 16 + 8 + 8 = 77 chars per record.
    assert all(len(line) == 77 for line in lines)
    assert lines[0].startswith("0000000000000001CHA+000000001234567+000048500")
    assert lines[1].startswith("0000000000000002LNA-000000000025050+000067500")
    assert lines[2].startswith("0000000000000003SVA+000000000000000+000000000")

    # Verify exact ACCTREC.cpy binary record + COMP-3 packing & round-trip decode.
    for idx, expected_bal, expected_rate in (
        (0, "12345.67", "0.048500"),
        (1, "-250.50", "0.067500"),
        (2, "0.00", "0.000000"),
    ):
        raw_bin = encode_acctrec_binary(case.inputs["accounts"][idx], acctrec=acct_copy)
        assert len(raw_bin) == record_def.byte_length
        decoded = decode_record(raw_bin, record_def)
        assert decoded["ACCT-CURRENT-BAL"] == expected_bal
        assert decoded["ACCT-INTEREST-RATE"] == expected_rate
        bal_field = acct_copy.get_field("ACCT-CURRENT-BAL")
        assert bal_field is not None and bal_field.pic is not None
        bal_bytes = raw_bin[bal_field.offset : bal_field.offset + bal_field.byte_length]
        assert decode_comp3(bal_bytes, bal_field.pic) == Decimal(expected_bal)


def test_build_intcalc_requests_use_explicit_includes_and_clock_pin() -> None:
    case = _valid_single_case()
    compile_req = build_intcalc_compile_request(case)
    run_req = build_intcalc_run_request(case)

    assert compile_req.kind == SandboxKind.COMPILE
    assert compile_req.entrypoint == DRIVER_FILENAME
    assert "-I" in compile_req.args and SAMPLES_REL_INCLUDE in compile_req.args
    assert "Makefile" not in compile_req.workdir_files
    assert f"{SAMPLES_REL_INCLUDE}/INTCALC.cbl" in compile_req.workdir_files
    assert f"{SAMPLES_REL_INCLUDE}/ACCTREC.cpy" in compile_req.workdir_files
    assert f"{SAMPLES_REL_INCLUDE}/DATEUTIL.cpy" in compile_req.workdir_files
    assert INPUT_FILENAME in run_req.workdir_files
    assert run_req.env["AS_OF_DATE"] == "20260329"
    assert "INTEREST.RPT" in run_req.collect
    assert "trace" in run_req.collect


def test_intcalc_validation_rejects_bad_inputs() -> None:
    # Missing required field
    bad_missing = _valid_single_case()
    del bad_missing["inputs"]["accounts"][0]["ACCT-CURRENT-BAL"]
    with pytest.raises(ValueError, match="ACCT-CURRENT-BAL"):
        load_intcalc_case(bad_missing)

    # Duplicate ACCT-NUMBER key (violates INDEXED RECORD KEY IS ACCT-NUMBER)
    bad_dup = _valid_single_case()
    bad_dup["inputs"]["accounts"].append(dict(bad_dup["inputs"]["accounts"][0]))
    with pytest.raises(ValueError, match="Duplicate ACCT-NUMBER"):
        load_intcalc_case(bad_dup)

    # Empty / oversized account key
    bad_key = _valid_single_case()
    bad_key["inputs"]["accounts"][0]["ACCT-NUMBER"] = "12345678901234567"
    with pytest.raises(ValueError, match="exceeds width 16"):
        load_intcalc_case(bad_key)

    # Invalid field width (ACCT-TYPE must be 2 chars and valid code)
    bad_type = _valid_single_case()
    bad_type["inputs"]["accounts"][0]["ACCT-TYPE"] = "CHECKING"
    with pytest.raises(ValueError, match="ACCT-TYPE"):
        load_intcalc_case(bad_type)

    # Invalid decimal string
    bad_dec = _valid_single_case()
    bad_dec["inputs"]["accounts"][0]["ACCT-CURRENT-BAL"] = "12.34.56"
    with pytest.raises(ValueError, match="Invalid decimal"):
        load_intcalc_case(bad_dec)

    # Excess decimal precision (more than 2 decimal places on S9(13)V99)
    bad_prec = _valid_single_case()
    bad_prec["inputs"]["accounts"][0]["ACCT-CURRENT-BAL"] = "10.123"
    with pytest.raises(ValueError, match="precision"):
        load_intcalc_case(bad_prec)

    # Float rejected by C2 CanonicalFixture
    bad_float = _valid_single_case()
    bad_float["inputs"]["accounts"][0]["ACCT-CURRENT-BAL"] = 10.50
    with pytest.raises(ValueError):
        load_intcalc_case(bad_float)


def test_intcalc_loader_runner_http_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify build_intcalc_run_request executes cleanly against gnucobol/runner.py HTTP /run."""
    client = TestClient(cobol_runner.app)

    def fake_run_subprocess(cmd, cwd, env, timeout_s, phase):
        if phase == "compile":
            assert "-ftraceall" in cmd
            assert "-I" in cmd
            assert any(str(arg).endswith("INTCALC.cbl") for arg in cmd)
            (cwd / "INTCALC_LOADER").write_bytes(b"fake-bin")
            return SandboxStatus.OK, 0, b"", b""
        assert (cwd / INPUT_FILENAME).is_file()
        assert env.get("COB_CURRENT_DATE") == "2026/03/29 00:00:00"
        (cwd / "ACCTMAST.DAT").write_bytes(b"INDEXED-ACCTMAST-MOCK")
        (cwd / "INTEREST.RPT").write_text(
            " INTEREST ACCRUAL REPORT\n"
            " BNKA000100000011 SV          $12,345.67     04.850000% ACT/365    29              $47.56          $12,393.23 \n",
            encoding="utf-8",
        )
        return SandboxStatus.OK, 0, b"Calculation Date: 03/29/2026\n", b""

    monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)
    req = build_intcalc_run_request(_valid_single_case())
    resp = client.post("/run", json=req.model_dump(mode="json"))
    assert resp.status_code == 200
    parsed = SandboxRunResponse.model_validate(resp.json())
    assert parsed.status == SandboxStatus.OK
    rpt = base64.b64decode(parsed.outputs["INTEREST.RPT"]).decode("utf-8")
    assert "BNKA000100000011" in rpt
