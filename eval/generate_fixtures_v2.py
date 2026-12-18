"""Generate canonical fixtures_v2/{VALENGN,INTCALC} using build_split_manifest and save_split_manifest."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from backend.core.contracts import CanonicalFixture, FixtureOrigin, FixtureSplit
from backend.sandboxes.fixture_split import build_split_manifest, save_split_manifest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _pad80(text: str) -> str:
    return text.ljust(80)[:80]


def _valengn_cases() -> list[tuple[str, str, dict[str, str]]]:
    # Valid bank codes from VALENGN.cbl: BNKA, BNKB, BNKC, CRDU, SAVL
    return [
        ("VALENGN-V2-0001", "20260115", {"function_code": "VACT", "input_data": _pad80("BNKA000100000001")}),
        ("VALENGN-V2-0002", "20260115", {"function_code": "VACT", "input_data": _pad80("XXXX000100000001")}),
        ("VALENGN-V2-0003", "20260115", {"function_code": "VACT", "input_data": _pad80("BNKB  0100000001")}),
        ("VALENGN-V2-0004", "20260115", {"function_code": "VACT", "input_data": _pad80("BNKC000100000000")}),
        ("VALENGN-V2-0005", "20240229", {"function_code": "VDAT", "input_data": _pad80("20240229")}),
        ("VALENGN-V2-0006", "20230228", {"function_code": "VDAT", "input_data": _pad80("20230229")}),
        ("VALENGN-V2-0007", "20260131", {"function_code": "VDAT", "input_data": _pad80("20260431")}),
        ("VALENGN-V2-0008", "20200229", {"function_code": "VDAT", "input_data": _pad80("20000229")}),
        ("VALENGN-V2-0009", "20260115", {"function_code": "VDAT", "input_data": _pad80("19000229")}),
        ("VALENGN-V2-0010", "20260115", {"function_code": "VAMT", "input_data": _pad80("000000000000000")}),
        ("VALENGN-V2-0011", "20260115", {"function_code": "VAMT", "input_data": _pad80("000000000000001")}),
        ("VALENGN-V2-0012", "20260115", {"function_code": "VAMT", "input_data": _pad80("999999999999999")}),
        ("VALENGN-V2-0013", "20260115", {"function_code": "VAMT", "input_data": _pad80("-00000000001000")}),
        ("VALENGN-V2-0014", "20260115", {"function_code": "LUHN", "input_data": _pad80("4539148803436467")}),
        ("VALENGN-V2-0015", "20260115", {"function_code": "LUHN", "input_data": _pad80("4539148803436460")}),
        ("VALENGN-V2-0016", "20260115", {"function_code": "FULL", "input_data": _pad80("CRDU000112345670    20260115")}),
        ("VALENGN-V2-0017", "20260115", {"function_code": "FULL", "input_data": _pad80("SAVL000276543210    20260230")}),
        ("VALENGN-V2-0018", "20260115", {"function_code": "FULL", "input_data": _pad80("ZZZZ000112345670    20260115")}),
        ("VALENGN-V2-0019", "20260115", {"function_code": "UNKN", "input_data": _pad80("BNKA000100000001")}),
        ("VALENGN-V2-0020", "20260115", {"function_code": "VACT", "input_data": _pad80("BNKC0001ABCDEFG1")}),
    ]


def _intcalc_cases() -> list[tuple[str, str, dict[str, object]]]:
    # Valid account types from ACCTREC.cpy: CH, SV, MM, CD, LN, MG, CC
    return [
        ("INTCALC-V2-0001", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000001", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "1000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0002", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000002", "ACCT-TYPE": "CH", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "0.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0003", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000003", "ACCT-TYPE": "CC", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "-500.00", "ACCT-INTEREST-RATE": "0.180000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0004", "20240229", {"accounts": [{"ACCT-NUMBER": "BNKA000100000004", "ACCT-TYPE": "MM", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "10000.00", "ACCT-INTEREST-RATE": "0.036500", "ACCT-OPEN-DATE": "20240101", "ACCT-LAST-STMT-DATE": "20240131"}]}),
        ("INTCALC-V2-0005", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000005", "ACCT-TYPE": "CD", "ACCT-STATUS": "C", "ACCT-CURRENT-BAL": "5000.00", "ACCT-INTEREST-RATE": "0.040000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0006", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000006", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "1000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260201"}]}),
        ("INTCALC-V2-0007", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000007", "ACCT-TYPE": "LN", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "123456.78", "ACCT-INTEREST-RATE": "0.062500", "ACCT-OPEN-DATE": "20240615", "ACCT-LAST-STMT-DATE": "20251231"}]}),
        ("INTCALC-V2-0008", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000008", "ACCT-TYPE": "MG", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "250000.00", "ACCT-INTEREST-RATE": "0.055000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20251201"}]}),
        ("INTCALC-V2-0009", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000009", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "100.00", "ACCT-INTEREST-RATE": "0.018250", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260114"}]}),
        ("INTCALC-V2-0010", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000010", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "999999999.99", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0011", "20260115", {"accounts": [
            {"ACCT-NUMBER": "BNKA000100000011", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "2000.00", "ACCT-INTEREST-RATE": "0.030000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"},
            {"ACCT-NUMBER": "BNKA000100000012", "ACCT-TYPE": "CH", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "500.00", "ACCT-INTEREST-RATE": "0.010000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"},
        ]}),
        ("INTCALC-V2-0012", "20260331", {"accounts": [{"ACCT-NUMBER": "BNKA000100000013", "ACCT-TYPE": "MM", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "750.50", "ACCT-INTEREST-RATE": "0.045000", "ACCT-OPEN-DATE": "20260101", "ACCT-LAST-STMT-DATE": "20260228"}]}),
        ("INTCALC-V2-0013", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000014", "ACCT-TYPE": "CD", "ACCT-STATUS": "F", "ACCT-CURRENT-BAL": "1500.00", "ACCT-INTEREST-RATE": "0.030000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0014", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000015", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "0.01", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0015", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000016", "ACCT-TYPE": "SV", "ACCT-STATUS": "D", "ACCT-CURRENT-BAL": "50000.00", "ACCT-INTEREST-RATE": "0.000000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0016", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000017", "ACCT-TYPE": "CH", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "2500.00", "ACCT-INTEREST-RATE": "0.025000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "00000000"}]}),
        ("INTCALC-V2-0017", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000018", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "1000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20260115", "ACCT-LAST-STMT-DATE": "20260115"}]}),
        ("INTCALC-V2-0018", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000019", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "333.33", "ACCT-INTEREST-RATE": "0.033300", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"}]}),
        ("INTCALC-V2-0019", "20260115", {"accounts": [{"ACCT-NUMBER": "BNKA000100000020", "ACCT-TYPE": "LN", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "10000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20200101", "ACCT-LAST-STMT-DATE": "20250115"}]}),
        ("INTCALC-V2-0020", "20260115", {"accounts": [
            {"ACCT-NUMBER": "BNKA000100000021", "ACCT-TYPE": "SV", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "1000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"},
            {"ACCT-NUMBER": "BNKA000100000022", "ACCT-TYPE": "CC", "ACCT-STATUS": "C", "ACCT-CURRENT-BAL": "1000.00", "ACCT-INTEREST-RATE": "0.050000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"},
            {"ACCT-NUMBER": "BNKA000100000023", "ACCT-TYPE": "MG", "ACCT-STATUS": "A", "ACCT-CURRENT-BAL": "5000.00", "ACCT-INTEREST-RATE": "0.040000", "ACCT-OPEN-DATE": "20250101", "ACCT-LAST-STMT-DATE": "20260101"},
        ]}),
    ]


def generate_fixtures_v2(out_root: Path | None = None) -> None:
    from decimal import Decimal

    root = out_root or (REPO_ROOT / "fixtures_v2")
    for mod, rows in [("VALENGN", _valengn_cases()), ("INTCALC", _intcalc_cases())]:
        mod_dir = root / mod
        if mod_dir.exists():
            shutil.rmtree(mod_dir)
        mod_dir.mkdir(parents=True, exist_ok=True)
        fixtures = [
            CanonicalFixture(
                case_id=cid,
                module=mod,
                split=FixtureSplit.REPAIR,
                as_of_date=as_of,
                origin=FixtureOrigin.BOUNDARY,
                inputs=inputs,
            )
            for cid, as_of, inputs in rows
        ]
        manifest = build_split_manifest(
            module=mod,
            fixtures=fixtures,
            heldout_ratio=Decimal("0.50"),
            respect_existing_splits=False,
        )
        heldout_set = set(manifest.heldout_case_ids)
        for fx in fixtures:
            sp = "heldout" if fx.case_id in heldout_set else "repair"
            cdir = mod_dir / fx.case_id
            cdir.mkdir(parents=True, exist_ok=True)
            (cdir / "case.json").write_text(
                json.dumps(
                    {
                        "case_id": fx.case_id,
                        "module": mod,
                        "split": sp,
                        "as_of_date": fx.as_of_date,
                        "origin": fx.origin.value,
                        "inputs": fx.inputs,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        save_split_manifest(manifest, mod_dir / "split.json")


if __name__ == "__main__":
    generate_fixtures_v2()
    print("Generated fixtures_v2 successfully.")
