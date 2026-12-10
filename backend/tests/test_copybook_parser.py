"""Focused tests for backend.sandboxes.copybook_parser."""

from __future__ import annotations

from decimal import Decimal

import pytest

from backend.sandboxes.copybook_parser import (
    CopybookParseError,
    decode_comp3,
    decode_display_numeric,
    decode_record,
    encode_comp3,
    encode_display_numeric,
    load_standard_copybooks,
    parse_copybook,
    parse_pic,
)


def test_parse_pic_variants_and_comp3_sizes() -> None:
    p1 = parse_pic("S9(13)V99", usage="COMP-3")
    assert p1.category == "numeric"
    assert p1.signed is True
    assert p1.integer_digits == 13
    assert p1.decimal_digits == 2
    assert p1.total_digits == 15
    assert p1.byte_length == 8

    p2 = parse_pic("S9(3)V9(6)", usage="COMP-3")
    assert p2.integer_digits == 3
    assert p2.decimal_digits == 6
    assert p2.total_digits == 9
    assert p2.byte_length == 5

    p3 = parse_pic("S9(5)", usage="COMP-3")
    assert p3.integer_digits == 5
    assert p3.decimal_digits == 0
    assert p3.byte_length == 3

    p4 = parse_pic("9(8)", usage="DISPLAY")
    assert p4.signed is False
    assert p4.byte_length == 8

    p5 = parse_pic("X(16)")
    assert p5.category == "alphanumeric"
    assert p5.byte_length == 16

    p6 = parse_pic("S99V99", usage="COMP-3")
    assert p6.integer_digits == 2
    assert p6.decimal_digits == 2
    assert p6.total_digits == 4
    assert p6.byte_length == 3

    with pytest.raises(CopybookParseError):
        parse_pic("")
    with pytest.raises(CopybookParseError):
        parse_pic("9(4)S")
    with pytest.raises(CopybookParseError):
        parse_pic("9(2)V9V9")
    with pytest.raises(CopybookParseError):
        parse_pic("X(4)", usage="COMP-3")


def test_load_all_four_standard_copybooks() -> None:
    books = load_standard_copybooks()
    assert set(books) == {"ACCTREC.cpy", "TXNREC.cpy", "DATEUTIL.cpy", "ERRCODES.cpy"}

    acct = books["ACCTREC.cpy"]
    bal = acct.get_field("ACCT-CURRENT-BAL")
    assert bal is not None
    assert bal.usage == "COMP-3"
    assert bal.pic is not None
    assert bal.pic.signed is True
    assert bal.pic.integer_digits == 13
    assert bal.pic.decimal_digits == 2
    assert bal.byte_length == 8
    assert bal.source.file == "ACCTREC.cpy"
    assert bal.source.line == 78

    rate = acct.get_field("ACCT-INTEREST-RATE")
    assert rate is not None
    assert rate.pic is not None
    assert rate.pic.integer_digits == 3
    assert rate.pic.decimal_digits == 6
    assert rate.byte_length == 5

    acct_redef = acct.get_field("ACCT-NUMBER-R")
    acct_num = acct.get_field("ACCT-NUMBER")
    assert acct_redef is not None and acct_num is not None
    assert acct_redef.offset == acct_num.offset
    assert acct_redef.byte_length == acct_num.byte_length == 16

    acct_type = acct.get_field("ACCT-TYPE")
    assert acct_type is not None
    assert any(c.name == "ACCT-TYPE-VALID" and "MM" in c.values for c in acct_type.conditions)

    txn = books["TXNREC.cpy"]
    txn_amt = txn.get_field("TXN-AMOUNT")
    txn_fee = txn.get_field("TXN-FEE-AMOUNT")
    assert txn_amt is not None and txn_amt.byte_length == 8
    assert txn_fee is not None and txn_fee.byte_length == 5
    assert txn.get_field("TXN-DATE-R").offset == txn.get_field("TXN-DATE").offset

    dateutil = books["DATEUTIL.cpy"]
    days_between = dateutil.get_field("WS-DAYS-BETWEEN")
    assert days_between is not None
    assert days_between.usage == "COMP-3"
    assert days_between.byte_length == 3
    days_in_month = dateutil.get_field("WS-DAYS-IN-MONTH")
    assert days_in_month is not None
    assert days_in_month.occurs == 12
    assert days_in_month.byte_length == 24
    assert dateutil.get_field("WS-CURRENT-DATE-INT").offset == dateutil.get_field("WS-CURRENT-DATE-FULL").offset

    errcodes = books["ERRCODES.cpy"]
    assert len(errcodes.records) == 5
    assert errcodes.get_field("ERR-INVALID-DATE").value == "1005"
    assert errcodes.get_field("ERR-LUHN-CHECK-FAILED").value == "1010"
    rc = errcodes.get_field("WS-RETURN-CODE")
    assert rc is not None
    assert any(c.name == "WS-RC-SUCCESS" and c.values == ("0000",) for c in rc.conditions)


def test_comp3_roundtrip_and_float_rejection() -> None:
    pic = parse_pic("S9(13)V99", usage="COMP-3")

    pos_raw = encode_comp3("12345.67", pic)
    assert len(pos_raw) == 8
    assert pos_raw[-1] & 0x0F == 0xC
    assert decode_comp3(pos_raw, pic) == Decimal("12345.67")

    neg_raw = encode_comp3("-987.65", pic)
    assert neg_raw[-1] & 0x0F == 0xD
    assert decode_comp3(neg_raw, pic) == Decimal("-987.65")

    zero_raw = encode_comp3(Decimal("0.00"), pic)
    assert decode_comp3(zero_raw, pic) == Decimal("0.00")

    rate_pic = parse_pic("S9(3)V9(6)", usage="COMP-3")
    rate_raw = encode_comp3("0.048500", rate_pic)
    assert decode_comp3(rate_raw, rate_pic) == Decimal("0.048500")

    # Binary float values must always be rejected for financial fields.
    with pytest.raises(TypeError):
        encode_comp3(12.34, pic)  # type: ignore[arg-type]

    unsigned_pic = parse_pic("9(5)V99", usage="COMP-3")
    u_raw = encode_comp3("42.50", unsigned_pic)
    assert u_raw[-1] & 0x0F == 0xF
    assert decode_comp3(u_raw, unsigned_pic) == Decimal("42.50")
    with pytest.raises(ValueError):
        encode_comp3("-1.00", unsigned_pic)

    # Corrupted BCD nibble or sign nibble must fail.
    with pytest.raises(ValueError):
        decode_comp3(b"\x1A\x00\x00\x00\x00\x00\x00\x0C", pic)
    with pytest.raises(ValueError):
        decode_comp3(b"\x00\x00\x00\x00\x00\x00\x00\x01", pic)


def test_display_numeric_and_record_decode() -> None:
    pic = parse_pic("S9(5)V99", usage="DISPLAY")
    enc_pos = encode_display_numeric("123.45", pic)
    assert enc_pos == b"0012345"
    assert decode_display_numeric(enc_pos, pic) == Decimal("123.45")

    enc_neg = encode_display_numeric("-123.45", pic)
    assert enc_neg == b"001234N"
    assert decode_display_numeric(enc_neg, pic) == Decimal("-123.45")

    with pytest.raises(TypeError):
        encode_display_numeric(123.45, pic)  # type: ignore[arg-type]

    copybook = parse_copybook(
        """
        01  SAMPLE-REC.
            05  ACCT-ID      PIC X(8).
            05  ACCT-BAL     PIC S9(5)V99 COMP-3.
            05  OPEN-DATE    PIC 9(8).
        """,
        filename="SAMPLE.cpy",
    )
    bal_field = copybook.get_field("ACCT-BAL")
    assert bal_field is not None and bal_field.pic is not None
    raw = b"ACCT0001" + encode_comp3("10.50", bal_field.pic) + b"20260329"
    decoded = decode_record(raw, copybook.records[0])
    assert decoded == {
        "ACCT-ID": "ACCT0001",
        "ACCT-BAL": "10.50",
        "OPEN-DATE": "20260329",
    }
