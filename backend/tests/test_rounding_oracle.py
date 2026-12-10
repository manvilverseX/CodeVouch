"""Focused tests for R4 empirical .xx5 rounding verification (backend.sandboxes.rounding_oracle)."""

from __future__ import annotations

import base64
from decimal import Decimal

import pytest

from backend.core.contracts import SandboxRunRequest, SandboxRunResponse, SandboxStatus
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.rounding_oracle import (
    build_xx5_boundary_fixtures,
    verify_intcalc_rounding,
)


def _fake_interest_rpt(acct_num: str, bal: str, rate_pct: str, int_amt: str, new_bal: str) -> str:
    return (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        f" {acct_num:<16s} LN          {('$' + bal):>11s}     {rate_pct}% 30/360      1               {('$' + int_amt):>6s}          {('$' + new_bal):>8s} \n"
    )


def _handler_for_amounts(amt_by_acct: dict[str, tuple[str, str, str]]) -> SandboxClient:
    def _handle(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        assert target == "cobol"
        lines = base64.b64decode(req.workdir_files["intcalc_accounts.txt"]).decode("utf-8").splitlines()
        acct_num = lines[0][:16].strip()
        bal, int_amt, new_bal = amt_by_acct[acct_num]
        rpt = _fake_interest_rpt(acct_num, bal, "01.800000", int_amt, new_bal)
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=15,
            outputs={"INTEREST.RPT": base64.b64encode(rpt.encode("utf-8")).decode("ascii")},
        )

    return SandboxClient(handler=_handle)


def test_xx5_boundary_fixtures_exact_decimal_math() -> None:
    fixtures = build_xx5_boundary_fixtures()
    assert len(fixtures) == 3
    assert [fx.case_id for fx in fixtures] == ["INTCALC-R4-001", "INTCALC-R4-002", "INTCALC-R4-003"]
    # Ensure zero floats in inputs
    for fx in fixtures:
        acct = fx.inputs["accounts"][0]
        assert isinstance(acct["ACCT-CURRENT-BAL"], str)
        assert isinstance(acct["ACCT-INTEREST-RATE"], str)


def test_r4_detects_half_away_from_zero_and_contradicts_comment() -> None:
    # Unmodified GnuCOBOL 3.1.2 INTCALC.cbl behavior (0.005 -> 0.01, 0.015 -> 0.02, 0.025 -> 0.03)
    client = _handler_for_amounts(
        {
            "R4HALFUP00000001": ("100.00", "0.01", "100.01"),
            "R4HALFUP00000002": ("300.00", "0.02", "300.02"),
            "R4HALFUP00000003": ("500.00", "0.03", "500.03"),
        }
    )
    report = verify_intcalc_rounding(client)
    assert report.consistent is True
    assert report.observed_rule == "half_away_from_zero"
    assert report.comment_contradiction_confirmed is True
    assert report.cases[0].exact_interest == Decimal("0.005")
    assert report.cases[0].observed_interest == Decimal("0.01")
    assert report.cases[2].exact_interest == Decimal("0.025")
    assert report.cases[2].observed_interest == Decimal("0.03")


def test_r4_distinguishes_bankers_and_truncation_and_reports_inconsistency() -> None:
    # Banker's rounding (M-002): 0.005 -> 0.00, 0.015 -> 0.02, 0.025 -> 0.02
    bankers_client = _handler_for_amounts(
        {
            "R4HALFUP00000001": ("100.00", "0.00", "100.00"),
            "R4HALFUP00000002": ("300.00", "0.02", "300.02"),
            "R4HALFUP00000003": ("500.00", "0.02", "500.02"),
        }
    )
    bankers_report = verify_intcalc_rounding(bankers_client)
    assert bankers_report.consistent is True
    assert bankers_report.observed_rule == "bankers_half_even"
    assert bankers_report.comment_contradiction_confirmed is False

    # Truncation (M-001): 0.005 -> 0.00, 0.015 -> 0.01, 0.025 -> 0.02
    trunc_client = _handler_for_amounts(
        {
            "R4HALFUP00000001": ("100.00", "0.00", "100.00"),
            "R4HALFUP00000002": ("300.00", "0.01", "300.01"),
            "R4HALFUP00000003": ("500.00", "0.02", "500.02"),
        }
    )
    trunc_report = verify_intcalc_rounding(trunc_client)
    assert trunc_report.consistent is True
    assert trunc_report.observed_rule == "truncation_down"

    # Inconsistent across cases -> must report INCONSISTENT rather than forcing a rule
    inconsistent_client = _handler_for_amounts(
        {
            "R4HALFUP00000001": ("100.00", "0.01", "100.01"),  # half_away_from_zero
            "R4HALFUP00000002": ("300.00", "0.01", "300.01"),  # truncation_down
            "R4HALFUP00000003": ("500.00", "0.02", "500.02"),  # bankers / truncation
        }
    )
    inc_report = verify_intcalc_rounding(inconsistent_client)
    assert inc_report.consistent is False
    assert inc_report.observed_rule == "INCONSISTENT"
