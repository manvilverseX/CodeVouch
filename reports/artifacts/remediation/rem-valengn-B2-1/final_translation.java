package com.codevouch.gen.valengn;

import com.codevouch.gen.CaseJson;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.file.Path;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Map;

public class ValengnTranslation {

    // WORKING-STORAGE fields
    private String wsLuhnInput = "";
    private BigDecimal wsLuhnLength = BigDecimal.ZERO;
    private BigDecimal wsLuhnSum = BigDecimal.ZERO;
    private BigDecimal wsLuhnDigit = BigDecimal.ZERO;
    private BigDecimal wsLuhnDoubled = BigDecimal.ZERO;
    private BigDecimal wsLuhnIdx = BigDecimal.ZERO;
    private BigDecimal wsLuhnPosition = BigDecimal.ZERO;
    private String wsLuhnDoubleFlag = "";
    private BigDecimal wsLuhnRemainder = BigDecimal.ZERO;
    private BigDecimal wsLuhnCheckDigit = BigDecimal.ZERO;

    private BigDecimal wsDvDate = BigDecimal.ZERO;
    private BigDecimal wsDvYyyy = BigDecimal.ZERO;
    private BigDecimal wsDvMm = BigDecimal.ZERO;
    private BigDecimal wsDvDd = BigDecimal.ZERO;
    private String wsDvLeapFlag = "";
    private BigDecimal wsDvMaxDays = BigDecimal.ZERO;
    private final BigDecimal[] wsDvMonthDays = new BigDecimal[] {
        new BigDecimal("31"), new BigDecimal("28"), new BigDecimal("31"),
        new BigDecimal("30"), new BigDecimal("31"), new BigDecimal("30"),
        new BigDecimal("31"), new BigDecimal("31"), new BigDecimal("30"),
        new BigDecimal("31"), new BigDecimal("30"), new BigDecimal("31")
    };

    private BigDecimal wsStrTally = BigDecimal.ZERO;
    private BigDecimal wsStrIdx = BigDecimal.ZERO;
    private String wsStrChar = "";

    private String wsAvBankCode = "";
    private String wsAvBranchCode = "";
    private String wsAvSequence = "";
    private BigDecimal wsAvCheckDigit = BigDecimal.ZERO;
    private BigDecimal wsAvComputedCheck = BigDecimal.ZERO;

    private String wsResult = "";
    private String wsErrorCode = "";
    private String wsErrorDesc = "";

    // Error codes from ERRCODES.cpy
    private final String errSuccess = "0000";
    private final String errSuccessWarn = "0004";
    private final String errInvalidAcctNum = "1001";
    private final String errInvalidAcctType = "1002";
    private final String errInvalidTxnType = "1003";
    private final String errInvalidAmount = "1004";
    private final String errInvalidDate = "1005";
    private final String errInvalidCheckDigit = "1006";
    private final String errMissingRequired = "1007";
    private final String errInvalidStatus = "1008";
    private final String errInvalidChannel = "1009";
    private final String errLuhnCheckFailed = "1010";

    private final String errAcctNotFound = "2001";
    private final String errAcctClosed = "2002";
    private final String errAcctFrozen = "2003";
    private final String errAcctDormant = "2004";
    private final String errAcctExists = "2005";
    private final String errAcctTypeMismatch = "2006";

    private final String errInsufficientFunds = "3001";
    private final String errExceedsLimit = "3002";
    private final String errDuplicateTxn = "3003";
    private final String errTxnTooOld = "3004";
    private final String errContraAcctInvalid = "3005";
    private final String errSameAccount = "3006";
    private final String errDailyLimitExceeded = "3007";
    private final String errHoldExceedsBalance = "3008";
    private final String errNegBalanceNotAllow = "3009";

    private final String errFileOpenFail = "9001";
    private final String errFileReadFail = "9002";
    private final String errFileWriteFail = "9003";
    private final String errFileNotFound = "9004";
    private final String errRecordLocked = "9005";
    private final String errSystemError = "9999";

    private String wsReturnCode = "";
    private String wsErrorMessage = "";
    private String wsErrorProgram = "";
    private String wsErrorParagraph = "";

    private final String[] wsBankCodeTable = new String[] {
        "BNKA", "BNKB", "BNKC", "CRDU", "SAVL"
    };
    private BigDecimal wsBankIdx = BigDecimal.ZERO;
    private String wsBankFound = "";

    // LINKAGE parameters
    private String lsFunctionCode = "";
    private String lsInputData = "";
    private String lsResultCode = "";
    private String lsErrorCode = "";
    private String lsErrorMessage = "";

    public static void main(String[] args) {
        Map<String, Object> root = CaseJson.parseFile(Path.of(args[0]));
        String asOfDate = CaseJson.getString(root, "as_of_date", "");
        Map<String, Object> inputs = CaseJson.getObject(root, "inputs");

        String functionCode = CaseJson.getString(inputs, "function_code", "");
        String inputData = CaseJson.getString(inputs, "input_data", "");

        Clock clock = Clock.fixed(LocalDate.parse(asOfDate, DateTimeFormatter.BASIC_ISO_DATE).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);

        ValengnTranslation prog = new ValengnTranslation();
        prog.run(functionCode, inputData);

        System.out.println("RESULT=" + padRight(prog.lsResultCode, 1));
        System.out.println("ERROR_CODE=" + padRight(prog.lsErrorCode, 4));
        System.out.println("ERROR_MESSAGE=" + padRight(prog.lsErrorMessage, 80));
        System.out.println("AS_OF_DATE=" + asOfDate);
    }

    public void run(String funcCode, String inputData) {
        this.lsFunctionCode = padRight(funcCode, 4);
        this.lsInputData = padRight(inputData, 80);
        this.lsResultCode = " ";
        this.lsErrorCode = "    ";
        this.lsErrorMessage = spacePad(80);

        mainDispatch();
    }

    private void mainDispatch() {
        wsResult = "Y";
        lsResultCode = "Y";
        wsErrorCode = spacePad(4);
        lsErrorCode = "    ";
        wsErrorMessage = spacePad(80);
        lsErrorMessage = spacePad(80);

        String evalKey = lsFunctionCode.trim();
        switch (evalKey) {
            case "VACT":
                validateAccountNumber();
                break;
            case "VDAT":
                validateDate();
                break;
            case "VAMT":
                validateAmount();
                break;
            case "LUHN":
                luhnCheck();
                break;
            case "FULL":
                fullValidation();
                break;
            default:
                wsResult = "N";
                lsResultCode = "N";
                wsErrorCode = "9999";
                lsErrorCode = "9999";
                wsErrorMessage = padRight("Unknown validation function", 80);
                lsErrorMessage = padRight("Unknown validation function", 80);
                break;
        }
    }

    private void validateAccountNumber() {
        wsAvBankCode = getSubstr(lsInputData, 1, 4);
        wsAvBranchCode = getSubstr(lsInputData, 5, 4);
        wsAvSequence = getSubstr(lsInputData, 9, 7);
        wsAvCheckDigit = parseNum(getSubstr(lsInputData, 16, 1));

        wsBankFound = "N";
        wsBankIdx = BigDecimal.ONE;
        while (wsBankIdx.compareTo(new BigDecimal("5")) <= 0) {
            int idxInt = wsBankIdx.intValueExact() - 1;
            if (idxInt >= 0 && idxInt < wsBankCodeTable.length) {
                if (wsAvBankCode.equals(wsBankCodeTable[idxInt])) {
                    wsBankFound = "Y";
                }
            }
            wsBankIdx = wsBankIdx.add(BigDecimal.ONE);
        }

        if (wsBankFound.equals("N")) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidAcctNum;
            lsErrorCode = errInvalidAcctNum;
            wsErrorMessage = padRight("Invalid bank code in account number", 80);
            lsErrorMessage = padRight("Invalid bank code in account number", 80);
            return;
        }

        wsStrTally = BigDecimal.ZERO;
        for (int i = 0; i < wsAvBranchCode.length(); i++) {
            if (wsAvBranchCode.charAt(i) == ' ') {
                wsStrTally = wsStrTally.add(BigDecimal.ONE);
            }
        }
        if (wsStrTally.compareTo(BigDecimal.ZERO) > 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidAcctNum;
            lsErrorCode = errInvalidAcctNum;
            wsErrorMessage = padRight("Branch code contains spaces", 80);
            lsErrorMessage = padRight("Branch code contains spaces", 80);
            return;
        }

        if (!isNumeric(wsAvSequence)) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidAcctNum;
            lsErrorCode = errInvalidAcctNum;
            wsErrorMessage = padRight("Account sequence must be numeric", 80);
            lsErrorMessage = padRight("Account sequence must be numeric", 80);
            return;
        }

        wsLuhnInput = padRight(getSubstr(lsInputData, 1, 16), 20);
        calculateLuhn();
    }

    private void validateDate() {
        String dateStr = getSubstr(lsInputData, 1, 8);
        wsDvDate = parseNum(dateStr);

        if (!isNumeric(dateStr)) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidDate;
            lsErrorCode = errInvalidDate;
            wsErrorMessage = padRight("Date must be numeric (YYYYMMDD)", 80);
            lsErrorMessage = padRight("Date must be numeric (YYYYMMDD)", 80);
            return;
        }

        wsDvYyyy = parseNum(dateStr.substring(0, 4));
        wsDvMm = parseNum(dateStr.substring(4, 6));
        wsDvDd = parseNum(dateStr.substring(6, 8));

        if (wsDvYyyy.compareTo(new BigDecimal("1900")) < 0 || wsDvYyyy.compareTo(new BigDecimal("2099")) > 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidDate;
            lsErrorCode = errInvalidDate;
            wsErrorMessage = padRight("Year must be between 1900 and 2099", 80);
            lsErrorMessage = padRight("Year must be between 1900 and 2099", 80);
            return;
        }

        if (wsDvMm.compareTo(BigDecimal.ONE) < 0 || wsDvMm.compareTo(new BigDecimal("12")) > 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidDate;
            lsErrorCode = errInvalidDate;
            wsErrorMessage = padRight("Month must be between 01 and 12", 80);
            lsErrorMessage = padRight("Month must be between 01 and 12", 80);
            return;
        }

        wsDvLeapFlag = "N";
        if (wsDvYyyy.divideAndRemainder(new BigDecimal("4"))[1].compareTo(BigDecimal.ZERO) == 0) {
            wsDvLeapFlag = "Y";
            if (wsDvYyyy.divideAndRemainder(new BigDecimal("100"))[1].compareTo(BigDecimal.ZERO) == 0) {
                wsDvLeapFlag = "N";
                if (wsDvYyyy.divideAndRemainder(new BigDecimal("400"))[1].compareTo(BigDecimal.ZERO) == 0) {
                    wsDvLeapFlag = "Y";
                }
            }
        }

        int mmIdx = wsDvMm.intValueExact() - 1;
        if (mmIdx >= 0 && mmIdx < wsDvMonthDays.length) {
            wsDvMaxDays = wsDvMonthDays[mmIdx];
        } else {
            wsDvMaxDays = BigDecimal.ZERO;
        }

        if (wsDvMm.compareTo(new BigDecimal("2")) == 0 && wsDvLeapFlag.equals("Y")) {
            wsDvMaxDays = new BigDecimal("29");
        }

        if (wsDvDd.compareTo(BigDecimal.ONE) < 0 || wsDvDd.compareTo(wsDvMaxDays) > 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidDate;
            lsErrorCode = errInvalidDate;
            String formattedMaxDays = String.format("%02d", wsDvMaxDays.intValueExact());
            String formattedMm = String.format("%02d", wsDvMm.intValueExact());
            String msg = "Day must be between 01 and " + formattedMaxDays + " for month " + formattedMm;
            wsErrorMessage = padRight(msg, 80);
            lsErrorMessage = padRight(msg, 80);
            return;
        }
    }

    private void validateAmount() {
        String amtSub = getSubstr(lsInputData, 1, 15);
        if (!isNumeric(amtSub)) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errInvalidAmount;
            lsErrorCode = errInvalidAmount;
            wsErrorMessage = padRight("Amount must be numeric", 80);
            lsErrorMessage = padRight("Amount must be numeric", 80);
            return;
        }

        if (amtSub.compareTo("999999999999999") > 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errExceedsLimit;
            lsErrorCode = errExceedsLimit;
            wsErrorMessage = padRight("Amount exceeds system maximum", 80);
            lsErrorMessage = padRight("Amount exceeds system maximum", 80);
        }
    }

    private void luhnCheck() {
        wsLuhnInput = padRight(lsInputData, 20);
        wsLuhnLength = new BigDecimal("20");
        while (wsLuhnLength.compareTo(BigDecimal.ONE) >= 0) {
            int pos = wsLuhnLength.intValueExact();
            if (pos <= wsLuhnInput.length() && wsLuhnInput.charAt(pos - 1) != ' ') {
                break;
            }
            wsLuhnLength = wsLuhnLength.subtract(BigDecimal.ONE);
        }
        calculateLuhn();
    }

    private void calculateLuhn() {
        wsLuhnSum = BigDecimal.ZERO;
        wsLuhnDoubleFlag = "N";

        wsLuhnIdx = wsLuhnLength;
        while (wsLuhnIdx.compareTo(BigDecimal.ONE) >= 0) {
            int idxInt = wsLuhnIdx.intValueExact();
            String charStr = "";
            if (idxInt >= 1 && idxInt <= wsLuhnInput.length()) {
                charStr = String.valueOf(wsLuhnInput.charAt(idxInt - 1));
            }
            wsLuhnDigit = isNumeric(charStr) ? parseNum(charStr) : BigDecimal.ZERO;

            if (isNumeric(charStr)) {
                if (wsLuhnDoubleFlag.equals("Y")) {
                    wsLuhnDoubled = wsLuhnDigit.multiply(new BigDecimal("2"));
                    if (wsLuhnDoubled.compareTo(new BigDecimal("9")) > 0) {
                        wsLuhnDoubled = wsLuhnDoubled.subtract(new BigDecimal("9"));
                    }
                    wsLuhnSum = wsLuhnSum.add(wsLuhnDoubled);
                    wsLuhnDoubleFlag = "N";
                } else {
                    wsLuhnSum = wsLuhnSum.add(wsLuhnDigit);
                    wsLuhnDoubleFlag = "Y";
                }
            }
            wsLuhnIdx = wsLuhnIdx.subtract(BigDecimal.ONE);
        }

        wsLuhnRemainder = wsLuhnSum.divideAndRemainder(new BigDecimal("10"))[1];

        if (wsLuhnRemainder.compareTo(BigDecimal.ZERO) != 0) {
            wsResult = "N";
            lsResultCode = "N";
            wsErrorCode = errLuhnCheckFailed;
            lsErrorCode = errLuhnCheckFailed;
            String sumStr = String.format("%05d", wsLuhnSum.intValueExact());
            String remStr = String.format("%01d", wsLuhnRemainder.intValueExact());
            String msg = "Luhn check failed (sum=" + sumStr + ", mod=" + remStr + ")";
            wsErrorMessage = padRight(msg, 80);
            lsErrorMessage = padRight(msg, 80);
        }
    }

    private void fullValidation() {
        lsFunctionCode = padRight("VACT", 4);
        validateAccountNumber();
        if (lsResultCode.equals("N")) {
            return;
        }

        String subDate = getSubstr(lsInputData, 21, 8);
        lsInputData = padRight(subDate + lsInputData.substring(8), 80);
        validateDate();
        if (lsResultCode.equals("N")) {
            return;
        }

        System.out.println("  Full validation passed for " + getSubstr(lsInputData, 1, 16));
    }

    private static String getSubstr(String src, int start1Based, int length) {
        if (src == null) src = "";
        int start = start1Based - 1;
        if (start < 0) start = 0;
        if (start >= src.length()) return spacePad(length);
        int end = Math.min(start + length, src.length());
        String res = src.substring(start, end);
        if (res.length() < length) {
            res = padRight(res, length);
        }
        return res;
    }

    private static String padRight(String s, int n) {
        if (s == null) s = "";
        if (s.length() >= n) {
            return s.substring(0, n);
        }
        StringBuilder sb = new StringBuilder(s);
        while (sb.length() < n) {
            sb.append(' ');
        }
        return sb.toString();
    }

    private static String spacePad(int n) {
        return padRight("", n);
    }

    private static boolean isNumeric(String s) {
        if (s == null || s.isEmpty()) return false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < '0' || c > '9') {
                return false;
            }
        }
        return true;
    }

    private static BigDecimal parseNum(String s) {
        if (s == null) return BigDecimal.ZERO;
        String trimmed = s.trim();
        if (trimmed.isEmpty() || !isNumeric(trimmed)) {
            return BigDecimal.ZERO;
        }
        try {
            return new BigDecimal(trimmed);
        } catch (NumberFormatException e) {
            return BigDecimal.ZERO;
        }
    }
}