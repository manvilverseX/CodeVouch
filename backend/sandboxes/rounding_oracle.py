"""R4 empirical .xx5 rounding verification against unmodified INTCALC.cbl using exact Decimal math."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

from backend.core.contracts import CanonicalFixture, FixtureOrigin, FixtureSplit, SandboxStatus
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.gnucobol.intcalc_driver import DEFAULT_SAMPLES_DIR, build_intcalc_run_request
from backend.sandboxes.semantic_diff import _parse_interest_rpt_line, parse_decimal_token

CENT = Decimal("0.01")


@dataclass(frozen=True)
class RoundingCaseEvidence:
    """Empirical comparison for one .xx5 boundary input on INTCALC.cbl."""

    case_id: str
    account_number: str
    principal: Decimal
    annual_rate: Decimal
    days: int
    year_basis: int
    exact_interest: Decimal
    observed_interest: Decimal
    candidate_half_away_from_zero: Decimal
    candidate_bankers_half_even: Decimal
    candidate_truncation_down: Decimal
    matching_rules: tuple[str, ...]


@dataclass(frozen=True)
class RoundingVerificationReport:
    """Aggregate empirical R4 rounding verdict across .xx5 boundary inputs."""

    module: str
    observed_rule: str
    consistent: bool
    comment_contradiction_confirmed: bool
    cases: tuple[RoundingCaseEvidence, ...]
    notes: str


def build_xx5_boundary_fixtures() -> list[CanonicalFixture]:
    """Construct reproducible C2 INTCALC .xx5 boundary fixtures under 30/360 (1 day, rate 1.80%)."""
    specs = (
        ("INTCALC-R4-001", "R4HALFUP00000001", "100.00"),  # exact = 0.005 (even hundredths=0)
        ("INTCALC-R4-002", "R4HALFUP00000002", "300.00"),  # exact = 0.015 (odd hundredths=1)
        ("INTCALC-R4-003", "R4HALFUP00000003", "500.00"),  # exact = 0.025 (even hundredths=2)
    )
    return [
        CanonicalFixture(
            case_id=case_id,
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date="20260310",
            origin=FixtureOrigin.BOUNDARY,
            inputs={
                "accounts": [
                    {
                        "ACCT-NUMBER": acct_num,
                        "ACCT-TYPE": "LN",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": bal,
                        "ACCT-INTEREST-RATE": "0.018000",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "20260309",
                    }
                ]
            },
        )
        for case_id, acct_num, bal in specs
    ]


def _decode_output_b64(outputs: dict[str, str], key: str) -> str:
    """Strictly decode a base64 sandbox output stream with channel-aware error context."""
    raw = outputs.get(key, "")
    if not raw:
        return ""
    try:
        decoded = base64.b64decode(raw.encode("ascii"), validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise ValueError(f"Malformed base64 in {key} output from sandbox: {exc}") from exc
    return decoded.decode("utf-8", errors="replace")


def _extract_account_interest_from_rpt(rpt_text: str, account_number: str) -> Decimal:
    for line in rpt_text.splitlines():
        parsed = _parse_interest_rpt_line(line)
        if parsed and parsed[0] == "detail":
            fields = parsed[1]
            if fields["ACCT-NUMBER"].strip() == account_number.strip():
                val = parse_decimal_token(fields["INT-AMT"])
                if val is None:
                    raise ValueError(f"Unable to parse INT-AMT {fields['INT-AMT']!r} from INTEREST.RPT")
                return val
    raise ValueError(f"Account {account_number!r} not found in INTEREST.RPT output.")


def verify_intcalc_rounding(
    sandbox_client: SandboxClient,
    *,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> RoundingVerificationReport:
    """Execute unmodified INTCALC.cbl on .xx5 boundary inputs and classify the observed rounding rule."""
    fixtures = build_xx5_boundary_fixtures()
    cases_evidence: list[RoundingCaseEvidence] = []

    for fx in fixtures:
        acct = fx.inputs["accounts"][0]
        acct_num = str(acct["ACCT-NUMBER"])
        principal = Decimal(str(acct["ACCT-CURRENT-BAL"]))
        annual_rate = Decimal(str(acct["ACCT-INTEREST-RATE"]))
        days = 1
        year_basis = 360
        exact = (principal * annual_rate * Decimal(days)) / Decimal(year_basis)

        cand_half_up = exact.quantize(CENT, rounding=ROUND_HALF_UP)
        cand_half_even = exact.quantize(CENT, rounding=ROUND_HALF_EVEN)
        cand_down = exact.quantize(CENT, rounding=ROUND_DOWN)

        req = build_intcalc_run_request(fx.model_dump(mode="json"), samples_dir=samples_dir)
        resp = sandbox_client.run_cobol(req)
        if resp.status != SandboxStatus.OK or resp.exit_code != 0:
            stderr = _decode_output_b64(resp.outputs, "stderr")
            raise RuntimeError(
                f"INTCALC sandbox execution failed for {fx.case_id} ({resp.status.value}): {stderr}"
            )

        rpt_text = _decode_output_b64(resp.outputs, "INTEREST.RPT")
        observed = _extract_account_interest_from_rpt(rpt_text, acct_num)

        matching: list[str] = []
        if observed == cand_half_up:
            matching.append("half_away_from_zero")
        if observed == cand_half_even:
            matching.append("bankers_half_even")
        if observed == cand_down:
            matching.append("truncation_down")

        cases_evidence.append(
            RoundingCaseEvidence(
                case_id=fx.case_id,
                account_number=acct_num,
                principal=principal,
                annual_rate=annual_rate,
                days=days,
                year_basis=year_basis,
                exact_interest=exact,
                observed_interest=observed,
                candidate_half_away_from_zero=cand_half_up,
                candidate_bankers_half_even=cand_half_even,
                candidate_truncation_down=cand_down,
                matching_rules=tuple(matching),
            )
        )

    common_rules = set(cases_evidence[0].matching_rules)
    for item in cases_evidence[1:]:
        common_rules &= set(item.matching_rules)

    if len(common_rules) == 1:
        observed_rule = next(iter(common_rules))
        consistent = True
    elif len(common_rules) > 1:
        observed_rule = "|".join(sorted(common_rules))
        consistent = True
    else:
        observed_rule = "INCONSISTENT"
        consistent = False

    comment_contradiction = consistent and observed_rule == "half_away_from_zero"
    notes = (
        "INTCALC.cbl:355-357 comment claims banker's rounding (half to even), "
        "whereas INTCALC.cbl:571 uses bare COBOL ROUNDED."
    )

    return RoundingVerificationReport(
        module="INTCALC",
        observed_rule=observed_rule,
        consistent=consistent,
        comment_contradiction_confirmed=comment_contradiction,
        cases=tuple(cases_evidence),
        notes=notes,
    )
