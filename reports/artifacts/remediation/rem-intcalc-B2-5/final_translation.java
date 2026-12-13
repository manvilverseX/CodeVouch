package com.codevouch.gen.intcalc;

import com.codevouch.gen.CaseJson;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class IntcalcTranslation {

    private Clock clock;
    private String asOfDate;

    // File statuses
    private String wsAcctFileStatus = "00";
    private String wsRptFileStatus = "00";

    // Interest fields
    private BigDecimal wsPrincipal = BigDecimal.ZERO.setScale(2);
    private BigDecimal wsAnnualRate = BigDecimal.ZERO.setScale(8);
    private BigDecimal wsDailyRate = BigDecimal.ZERO.setScale(12);
    private BigDecimal wsPeriodRate = BigDecimal.ZERO.setScale(8);
    private BigDecimal wsDaysInPeriod = BigDecimal.ZERO.setScale(0);
    private BigDecimal wsDaysInYear = BigDecimal.ZERO.setScale(0);
    private BigDecimal wsInterestAmount = BigDecimal.ZERO.setScale(2);
    private BigDecimal wsAccruedTotal = BigDecimal.ZERO.setScale(2);
    private BigDecimal wsCompoundFactor = BigDecimal.ZERO.setScale(12);
    private BigDecimal wsDailyInterest = BigDecimal.ZERO.setScale(6);
    private BigDecimal wsRunningBalance = BigDecimal.ZERO.setScale(2);

    // Day count fields
    private String wsDcConvention = "       ";
    private String wsDcStartDate = "00000000";
    private String wsDcStartYyyy = "0000";
    private String wsDcStartMm = "00";
    private String wsDcStartDd = "00";
    private String wsDcEndDate = "00000000";
    private String wsDcEndYyyy = "0000";
    private String wsDcEndMm = "00";
    private String wsDcEndDd = "00";
    private BigDecimal wsDcActualDays = BigDecimal.ZERO.setScale(0);
    private BigDecimal wsDc30360Days = BigDecimal.ZERO.setScale(0);
    private int wsDcD1 = 0;
    private int wsDcD2 = 0;
    private int wsDcM1 = 0;
    private int wsDcM2 = 0;
    private int wsDcY1 = 0;
    private int wsDcY2 = 0;

    // Schedule control
    private int wsNumPeriods = 0;
    private int wsPeriodIdx = 0;
    private int wsMaxPeriods = 60;

    // Schedule entries
    private int[] wsSchedPeriod = new int[61];
    private BigDecimal[] wsSchedStartBal = new BigDecimal[61];
    private BigDecimal[] wsSchedInterest = new BigDecimal[61];
    private BigDecimal[] wsSchedEndBal = new BigDecimal[61];
    private BigDecimal[] wsSchedRate = new BigDecimal[61];
    private int[] wsSchedDays = new int[61];

    // Tier table
    private int wsNumTiers = 4;
    private BigDecimal wsTierMin1 = new BigDecimal("0").setScale(2);
    private BigDecimal wsTierMax1 = new BigDecimal("9999.99").setScale(2);
    private BigDecimal wsTierRate1 = new BigDecimal("0.000100").setScale(6);
    private BigDecimal wsTierMin2 = new BigDecimal("10000.00").setScale(2);
    private BigDecimal wsTierMax2 = new BigDecimal("49999.99").setScale(2);
    private BigDecimal wsTierRate2 = new BigDecimal("0.020000").setScale(6);
    private BigDecimal wsTierMin3 = new BigDecimal("50000.00").setScale(2);
    private BigDecimal wsTierMax3 = new BigDecimal("249999.99").setScale(2);
    private BigDecimal wsTierRate3 = new BigDecimal("0.035000").setScale(6);
    private BigDecimal wsTierMin4 = new BigDecimal("250000.00").setScale(2);
    private BigDecimal wsTierMax4 = new BigDecimal("9999999999999.99").setScale(2);
    private BigDecimal wsTierRate4 = new BigDecimal("0.048500").setScale(6);

    // Date work areas (DATEUTIL)
    private String wsCurrentYyyy = "0000";
    private String wsCurrentMm = "00";
    private String wsCurrentDd = "00";
    private String wsCurrentDateInt = "00000000";
    private String wsCurrentHh = "00";
    private String wsCurrentMi = "00";
    private String wsCurrentSs = "00";
    private String wsCurrentHs = "00";
    private String wsWorkDate1 = "00000000";
    private String wsWorkDate2 = "00000000";
    private long wsJulian1 = 0;
    private long wsJulian2 = 0;
    private BigDecimal wsDaysBetween = BigDecimal.ZERO.setScale(0);
    private int[] wsDaysInMonths = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    private String wsLeapYearFlag = " ";
    private int wsWorkYear = 0;
    private int wsWorkMonth = 0;
    private int wsWorkDay = 0;
    private int wsYearDays = 0;
    private String wsDayCountConv = "       ";
    private String wsFormattedDate = "          ";
    private String wsFormattedDateLong = "                    ";
    private String[] wsMonthNames = {
        "January  ", "February ", "March    ", "April    ", "May      ", "June     ",
        "July     ", "August   ", "September", "October  ", "November ", "December "
    };

    // Processing counters
    private int wsAcctsProcessed = 0;
    private BigDecimal wsTotalIntAccrued = BigDecimal.ZERO.setScale(2);

    // Report fields & Display fields
    private String wsRdAcct = "                ";
    private String wsRdType = "    ";
    private String wsRdBal = "               ";
    private String wsRdRate = "         ";
    private String wsRdConv = "       ";
    private String wsRdDays = "      ";
    private String wsRdInt = "               ";
    private String wsRdNewbal = "               ";
    private String wsRtTotal = "                    ";
    private String wsRtCount = "      ";
    private String wsDisplayAmt = "               ";
    private String wsDisplayRate = "         ";
    private String wsEofFlag = "N";

    // Account record fields
    private String acctNumber = "                ";
    private String acctBankCode = "    ";
    private String acctBranchCode = "    ";
    private int acctSequence = 0;
    private int acctCheckDigit = 0;
    private String acctType = "  ";
    private String acctStatus = " ";
    private String acctCustId = "            ";
    private String acctLastName = "                              ";
    private String acctFirstName = "                    ";
    private String acctMiddleInit = " ";
    private String acctCustSsn = "           ";
    private String acctCustDob = "00000000";
    private String acctCustPhone = "              ";
    private String acctCustEmail = "                                                            ";
    private String acctAddrLine1 = "                                        ";
    private String acctAddrLine2 = "                                        ";
    private String acctAddrCity = "                              ";
    private String acctAddrState = "  ";
    private String acctAddrZip = "          ";
    private BigDecimal acctCurrentBal = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctAvailableBal = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctPendingBal = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctHoldAmount = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctCreditLimit = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctInterestRate = BigDecimal.ZERO.setScale(6);
    private BigDecimal acctAccruedInt = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctYtdInterest = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctYtdFees = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctOverdraftLimit = BigDecimal.ZERO.setScale(2);
    private BigDecimal acctMinBalance = BigDecimal.ZERO.setScale(2);
    private String acctOpenDate = "00000000";
    private String acctCloseDate = "00000000";
    private String acctLastTxnDate = "00000000";
    private String acctLastStmtDate = "00000000";
    private String acctMaturityDate = "00000000";
    private String acctNextReview = "00000000";
    private int acctTxnCountMtd = 0;
    private int acctTxnCountYtd = 0;
    private int acctNsfCountYtd = 0;
    private int acctOdCountYtd = 0;
    private String acctStmtFlag = " ";
    private String acctOdProtectFlag = " ";
    private String acctEscheatFlag = " ";
    private String acctVipFlag = " ";
    private String acctFiller = "                    ";

    private List<Map<String, Object>> accountInputs = new ArrayList<>();
    private List<String> interestReportLines = new ArrayList<>();

    public IntcalcTranslation(String caseJsonPath) {
        Map<String, Object> root = CaseJson.parseFile(Path.of(caseJsonPath));
        asOfDate = CaseJson.getString(root, "as_of_date", "20260329");
        if (asOfDate == null || asOfDate.isEmpty() || asOfDate.equals("00000000")) {
            asOfDate = "20260329";
        }
        clock = Clock.fixed(LocalDate.parse(asOfDate, DateTimeFormatter.BASIC_ISO_DATE).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);
        Map<String, Object> inputs = CaseJson.getObject(root, "inputs");
        if (inputs != null) {
            List<Object> accts = CaseJson.getArray(inputs, "accounts");
            if (accts != null) {
                for (Object o : accts) {
                    if (o instanceof Map) {
                        @SuppressWarnings("unchecked")
                        Map<String, Object> map = (Map<String, Object>) o;
                        accountInputs.add(map);
                    }
                }
            }
        }
        for (int i = 0; i <= 60; i++) {
            wsSchedStartBal[i] = BigDecimal.ZERO.setScale(2);
            wsSchedInterest[i] = BigDecimal.ZERO.setScale(2);
            wsSchedEndBal[i] = BigDecimal.ZERO.setScale(2);
            wsSchedRate[i] = BigDecimal.ZERO.setScale(8);
        }
    }

    public static void main(String[] args) {
        String casePath = args.length > 0 ? args[0] : "case.json";
        String outDir = args.length > 1 ? args[1] : ".";
        IntcalcTranslation app = new IntcalcTranslation(casePath);
        app.run();
        try {
            Path outPath = Path.of(outDir, "INTEREST.RPT");
            Files.write(outPath, app.interestReportLines);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public void run() {
        performMainControl();
    }

    private void performMainControl() {
        performInitialize();
        performDemonstrateConventions();
        performProcessAccounts();
        performTerminate();
    }

    private void performInitialize() {
        System.out.println("================================================");
        System.out.println("  INTCALC - Interest Calculator");
        System.out.println("  COBOL Banking Masterclass");
        System.out.println("================================================");
        System.out.println("");

        LocalDate currentDate = LocalDate.now(clock);
        wsCurrentYyyy = String.format("%04d", currentDate.getYear());
        wsCurrentMm = String.format("%02d", currentDate.getMonthValue());
        wsCurrentDd = String.format("%02d", currentDate.getDayOfMonth());
        wsCurrentDateInt = wsCurrentYyyy + wsCurrentMm + wsCurrentDd;

        System.out.println("Calculation Date: " + String.format("%02d", Integer.parseInt(wsCurrentMm)) + "/" + String.format("%02d", Integer.parseInt(wsCurrentDd)) + "/" + String.format("%04d", Integer.parseInt(wsCurrentYyyy)));
        System.out.println("");
    }

    private void performDemonstrateConventions() {
        System.out.println("================================================");
        System.out.println("  Day-Count Convention Demonstration");
        System.out.println("================================================");
        System.out.println("");
        System.out.println("  Same dates, different conventions = different");
        System.out.println("  interest amounts. This is real banking math.");
        System.out.println("");

        wsDcStartDate = "20260131";
        wsDcEndDate = "20260301";

        System.out.println("  Period: 01/31/2026 to 03/01/2026");
        System.out.println("  Principal: $100,000.00  Rate: 5.00%");
        System.out.println("");

        // ACT/360
        wsDcConvention = padRight("ACT/360", 7);
        performCalcActualDays();
        wsDaysInYear = new BigDecimal("360").setScale(0);
        wsInterestAmount = new BigDecimal("100000.00")
                .multiply(new BigDecimal("0.05"))
                .multiply(wsDcActualDays)
                .divide(wsDaysInYear, 2, RoundingMode.HALF_UP);
        moveDisplayAmt(wsInterestAmount);
        System.out.println("  ACT/360: " + wsDcActualDays.intValueExact() + " actual days / 360 = " + wsDisplayAmt);

        // ACT/365
        wsDcConvention = padRight("ACT/365", 7);
        performCalcActualDays();
        wsDaysInYear = new BigDecimal("365").setScale(0);
        wsInterestAmount = new BigDecimal("100000.00")
                .multiply(new BigDecimal("0.05"))
                .multiply(wsDcActualDays)
                .divide(wsDaysInYear, 2, RoundingMode.HALF_UP);
        moveDisplayAmt(wsInterestAmount);
        System.out.println("  ACT/365: " + wsDcActualDays.intValueExact() + " actual days / 365 = " + wsDisplayAmt);

        // 30/360
        wsDcConvention = padRight("30/360 ", 7);
        performCalc30360Days();
        wsDaysInYear = new BigDecimal("360").setScale(0);
        wsInterestAmount = new BigDecimal("100000.00")
                .multiply(new BigDecimal("0.05"))
                .multiply(wsDc30360Days)
                .divide(wsDaysInYear, 2, RoundingMode.HALF_UP);
        moveDisplayAmt(wsInterestAmount);
        System.out.println("  30/360:  " + wsDc30360Days.intValueExact() + " calculated days / 360 = " + wsDisplayAmt);

        System.out.println("");
        System.out.println("  Notice how ACT/360 yields more interest than");
        System.out.println("  ACT/365 - banks prefer it for loans (borrower");
        System.out.println("  pays more). 30/360 smooths out month lengths.");
        System.out.println("");

        System.out.println("================================================");
        System.out.println("  Compound Interest Schedule (Monthly, 12 months)");
        System.out.println("================================================");
        System.out.println("");

        wsPrincipal = new BigDecimal("100000.00").setScale(2);
        wsAnnualRate = new BigDecimal("0.048500").setScale(8);
        wsNumPeriods = 12;
        wsRunningBalance = wsPrincipal;

        System.out.println("  Principal: $100,000.00  Rate: 4.85% APY");
        System.out.println("  Compounding: Monthly");
        System.out.println("");
        System.out.println("  Period  Start Balance     Interest       End Balance");
        System.out.println("  ------  ----------------  -----------    ----------------");

        for (wsPeriodIdx = 1; wsPeriodIdx <= wsNumPeriods; wsPeriodIdx++) {
            wsSchedPeriod[wsPeriodIdx] = wsPeriodIdx;
            wsSchedStartBal[wsPeriodIdx] = wsRunningBalance;

            wsInterestAmount = wsRunningBalance
                    .multiply(wsAnnualRate.divide(new BigDecimal("12"), 12, RoundingMode.DOWN))
                    .setScale(2, RoundingMode.HALF_UP);
            wsSchedInterest[wsPeriodIdx] = wsInterestAmount;

            wsRunningBalance = wsRunningBalance.add(wsInterestAmount);
            wsSchedEndBal[wsPeriodIdx] = wsRunningBalance;

            String startBalStr = formatPicBal(wsSchedStartBal[wsPeriodIdx]);
            String intAmtStr = formatPicBal(wsSchedInterest[wsPeriodIdx]);
            String endBalStr = formatPicBal(wsSchedEndBal[wsPeriodIdx]);

            System.out.println("  " + String.format("%03d", wsPeriodIdx) + "      " + startBalStr + "    " + intAmtStr + "    " + endBalStr);
        }

        wsInterestAmount = wsRunningBalance.subtract(wsPrincipal);
        moveDisplayAmt(wsInterestAmount);
        System.out.println("");
        System.out.println("  Total Interest Earned: " + wsDisplayAmt);
        moveDisplayAmt(wsRunningBalance);
        System.out.println("  Final Balance:        " + wsDisplayAmt);
        System.out.println("");
    }

    private void performCalcActualDays() {
        long d1 = integerOfDate(wsDcEndDate);
        long d2 = integerOfDate(wsDcStartDate);
        wsDcActualDays = new BigDecimal(d1 - d2).setScale(0);
    }

    private void performCalc30360Days() {
        wsDcD1 = Integer.parseInt(wsDcStartDd);
        wsDcD2 = Integer.parseInt(wsDcEndDd);
        wsDcM1 = Integer.parseInt(wsDcStartMm);
        wsDcM2 = Integer.parseInt(wsDcEndMm);
        wsDcY1 = Integer.parseInt(wsDcStartYyyy);
        wsDcY2 = Integer.parseInt(wsDcEndYyyy);

        if (wsDcD1 == 31) {
            wsDcD1 = 30;
        }
        if (wsDcD1 == 30 && wsDcD2 == 31) {
            wsDcD2 = 30;
        }

        long days = (wsDcY2 - wsDcY1) * 360L
                + (wsDcM2 - wsDcM1) * 30L
                + (wsDcD2 - wsDcD1);
        wsDc30360Days = new BigDecimal(days).setScale(0);
    }

    private void performProcessAccounts() {
        System.out.println("================================================");
        System.out.println("  Processing Interest for All Accounts");
        System.out.println("================================================");
        System.out.println("");

        wsAcctFileStatus = "00";
        if (!wsAcctFileStatus.equals("00")) {
            System.out.println("Cannot open Account Master File");
            System.out.println("Status: " + wsAcctFileStatus);
            return;
        }

        interestReportLines.add(buildRptHeader1());
        interestReportLines.add(buildRptHeader2());
        interestReportLines.add(buildRptColHdr());
        interestReportLines.add(buildRptHeader2());

        wsEofFlag = "N";

        // Sort accounts ascending by ACCT-NUMBER
        List<Map<String, Object>> sortedAccounts = new ArrayList<>(accountInputs);
        sortedAccounts.sort((a, b) -> {
            String numA = CaseJson.getString(a, "ACCT-NUMBER", "");
            String numB = CaseJson.getString(b, "ACCT-NUMBER", "");
            return numA.compareTo(numB);
        });

        for (Map<String, Object> acctMap : sortedAccounts) {
            loadAccountFromMap(acctMap);
            performCalcAccountInterest();
        }

        interestReportLines.add(buildRptFooter());
        
        wsRtTotal = formatPicTotal(wsTotalIntAccrued);
        wsRtCount = formatPicCount(wsAcctsProcessed);
        interestReportLines.add(buildRptTotalLine());

        System.out.println("");
        System.out.println("Interest processing complete.");
        System.out.println("Accounts processed: " + String.format("%07d", wsAcctsProcessed));
        moveDisplayAmt(wsTotalIntAccrued);
        System.out.println("Total interest:     " + wsDisplayAmt);
        System.out.println("");
    }

    private void loadAccountFromMap(Map<String, Object> m) {
        acctNumber = padRight(CaseJson.getString(m, "ACCT-NUMBER", ""), 16);
        if (acctNumber.length() >= 4) acctBankCode = acctNumber.substring(0, 4);
        if (acctNumber.length() >= 8) acctBranchCode = acctNumber.substring(4, 8);
        if (acctNumber.length() >= 15) {
            try { acctSequence = Integer.parseInt(acctNumber.substring(8, 15)); } catch(Exception e) { acctSequence = 0; }
        }
        if (acctNumber.length() >= 16) {
            try { acctCheckDigit = Integer.parseInt(acctNumber.substring(15, 16)); } catch(Exception e) { acctCheckDigit = 0; }
        }

        acctType = padRight(CaseJson.getString(m, "ACCT-TYPE", ""), 2);
        acctStatus = padRight(CaseJson.getString(m, "ACCT-STATUS", ""), 1);
        acctCustId = padRight(CaseJson.getString(m, "ACCT-CUST-ID", ""), 12);
        acctLastName = padRight(CaseJson.getString(m, "ACCT-LAST-NAME", ""), 30);
        acctFirstName = padRight(CaseJson.getString(m, "ACCT-FIRST-NAME", ""), 20);
        acctMiddleInit = padRight(CaseJson.getString(m, "ACCT-MIDDLE-INIT", ""), 1);
        acctCustSsn = padRight(CaseJson.getString(m, "ACCT-CUST-SSN", ""), 11);
        acctCustDob = padRight(CaseJson.getString(m, "ACCT-CUST-DOB", "00000000"), 8);
        acctCustPhone = padRight(CaseJson.getString(m, "ACCT-CUST-PHONE", ""), 14);
        acctCustEmail = padRight(CaseJson.getString(m, "ACCT-CUST-EMAIL", ""), 60);
        acctAddrLine1 = padRight(CaseJson.getString(m, "ACCT-ADDR-LINE1", ""), 40);
        acctAddrLine2 = padRight(CaseJson.getString(m, "ACCT-ADDR-LINE2", ""), 40);
        acctAddrCity = padRight(CaseJson.getString(m, "ACCT-ADDR-CITY", ""), 30);
        acctAddrState = padRight(CaseJson.getString(m, "ACCT-ADDR-STATE", ""), 2);
        acctAddrZip = padRight(CaseJson.getString(m, "ACCT-ADDR-ZIP", ""), 10);

        acctCurrentBal = parseDec(CaseJson.getString(m, "ACCT-CURRENT-BAL", "0"), 2);
        acctAvailableBal = parseDec(CaseJson.getString(m, "ACCT-AVAILABLE-BAL", "0"), 2);
        acctPendingBal = parseDec(CaseJson.getString(m, "ACCT-PENDING-BAL", "0"), 2);
        acctHoldAmount = parseDec(CaseJson.getString(m, "ACCT-HOLD-AMOUNT", "0"), 2);
        acctCreditLimit = parseDec(CaseJson.getString(m, "ACCT-CREDIT-LIMIT", "0"), 2);
        acctInterestRate = parseDec(CaseJson.getString(m, "ACCT-INTEREST-RATE", "0"), 6);
        acctAccruedInt = parseDec(CaseJson.getString(m, "ACCT-ACCRUED-INT", "0"), 2);
        acctYtdInterest = parseDec(CaseJson.getString(m, "ACCT-YTD-INTEREST", "0"), 2);
        acctYtdFees = parseDec(CaseJson.getString(m, "ACCT-YTD-FEES", "0"), 2);
        acctOverdraftLimit = parseDec(CaseJson.getString(m, "ACCT-OVERDRAFT-LIMIT", "0"), 2);
        acctMinBalance = parseDec(CaseJson.getString(m, "ACCT-MIN-BALANCE", "0"), 2);

        acctOpenDate = padRight(CaseJson.getString(m, "ACCT-OPEN-DATE", "00000000"), 8);
        acctCloseDate = padRight(CaseJson.getString(m, "ACCT-CLOSE-DATE", "00000000"), 8);
        acctLastTxnDate = padRight(CaseJson.getString(m, "ACCT-LAST-TXN-DATE", "00000000"), 8);
        acctLastStmtDate = padRight(CaseJson.getString(m, "ACCT-LAST-STMT-DATE", "00000000"), 8);
        acctMaturityDate = padRight(CaseJson.getString(m, "ACCT-MATURITY-DATE", "00000000"), 8);
        acctNextReview = padRight(CaseJson.getString(m, "ACCT-NEXT-REVIEW", "00000000"), 8);

        try { acctTxnCountMtd = Integer.parseInt(CaseJson.getString(m, "ACCT-TXN-COUNT-MTD", "0")); } catch(Exception e) { acctTxnCountMtd = 0; }
        try { acctTxnCountYtd = Integer.parseInt(CaseJson.getString(m, "ACCT-TXN-COUNT-YTD", "0")); } catch(Exception e) { acctTxnCountYtd = 0; }
        try { acctNsfCountYtd = Integer.parseInt(CaseJson.getString(m, "ACCT-NSF-COUNT-YTD", "0")); } catch(Exception e) { acctNsfCountYtd = 0; }
        try { acctOdCountYtd = Integer.parseInt(CaseJson.getString(m, "ACCT-OD-COUNT-YTD", "0")); } catch(Exception e) { acctOdCountYtd = 0; }

        acctStmtFlag = padRight(CaseJson.getString(m, "ACCT-STMT-FLAG", " "), 1);
        acctOdProtectFlag = padRight(CaseJson.getString(m, "ACCT-OD-PROTECT-FLAG", " "), 1);
        acctEscheatFlag = padRight(CaseJson.getString(m, "ACCT-ESCHEAT-FLAG", " "), 1);
        acctVipFlag = padRight(CaseJson.getString(m, "ACCT-VIP-FLAG", " "), 1);
        acctFiller = padRight(CaseJson.getString(m, "ACCT-FILLER", ""), 20);
    }

    private BigDecimal parseDec(String val, int scale) {
        if (val == null || val.trim().isEmpty()) {
            return BigDecimal.ZERO.setScale(scale);
        }
        try {
            return new BigDecimal(val.trim()).setScale(scale, RoundingMode.DOWN);
        } catch (Exception e) {
            return BigDecimal.ZERO.setScale(scale);
        }
    }

    private void performCalcAccountInterest() {
        if (acctInterestRate.compareTo(BigDecimal.ZERO) == 0) {
            return;
        }
        if (acctStatus.equals("C")) {
            return;
        }

        wsAcctsProcessed++;

        if (acctType.equals("CH") || acctType.equals("SV")) {
            wsDcConvention = padRight("ACT/365", 7);
        } else if (acctType.equals("MM") || acctType.equals("CD")) {
            wsDcConvention = padRight("ACT/360", 7);
        } else if (acctType.equals("LN") || acctType.equals("MG")) {
            wsDcConvention = padRight("30/360 ", 7);
        } else {
            wsDcConvention = padRight("ACT/365", 7);
        }

        if (acctLastStmtDate != null && !acctLastStmtDate.equals("00000000") && !acctLastStmtDate.trim().isEmpty()) {
            wsDcStartDate = acctLastStmtDate;
        } else {
            wsDcStartDate = acctOpenDate;
        }
        wsDcEndDate = wsCurrentDateInt;

        // Parse date work areas for 30/360 and actual days
        wsDcStartYyyy = wsDcStartDate.length() >= 4 ? wsDcStartDate.substring(0, 4) : "0000";
        wsDcStartMm = wsDcStartDate.length() >= 6 ? wsDcStartDate.substring(4, 6) : "00";
        wsDcStartDd = wsDcStartDate.length() >= 8 ? wsDcStartDate.substring(6, 8) : "00";

        wsDcEndYyyy = wsDcEndDate.length() >= 4 ? wsDcEndDate.substring(0, 4) : "0000";
        wsDcEndMm = wsDcEndDate.length() >= 6 ? wsDcEndDate.substring(4, 6) : "00";
        wsDcEndDd = wsDcEndDate.length() >= 8 ? wsDcEndDate.substring(6, 8) : "00";

        if (wsDcConvention.trim().equals("ACT/360") || wsDcConvention.trim().equals("ACT/365")) {
            performCalcActualDays();
            wsDaysInPeriod = wsDcActualDays;
        } else if (wsDcConvention.trim().equals("30/360")) {
            performCalc30360Days();
            wsDaysInPeriod = wsDc30360Days;
        }

        if (wsDcConvention.trim().equals("ACT/365")) {
            wsDaysInYear = new BigDecimal("365").setScale(0);
        } else {
            wsDaysInYear = new BigDecimal("360").setScale(0);
        }

        wsAnnualRate = acctInterestRate;
        wsPrincipal = acctCurrentBal;

        if (wsPrincipal.compareTo(BigDecimal.ZERO) > 0 && wsDaysInPeriod.compareTo(BigDecimal.ZERO) > 0) {
            wsInterestAmount = wsPrincipal
                    .multiply(wsAnnualRate)
                    .multiply(wsDaysInPeriod)
                    .divide(wsDaysInYear, 2, RoundingMode.HALF_UP);
        } else {
            wsInterestAmount = BigDecimal.ZERO.setScale(2);
        }

        acctAccruedInt = acctAccruedInt.add(wsInterestAmount);
        wsTotalIntAccrued = wsTotalIntAccrued.add(wsInterestAmount);

        BigDecimal rdRateVal = wsAnnualRate.multiply(new BigDecimal("100")).setScale(6, RoundingMode.DOWN);
        BigDecimal rdNewBal = acctCurrentBal.add(wsInterestAmount);

        wsRdAcct = padRight(acctNumber, 16);
        wsRdType = padRight(acctType, 4);
        wsRdBal = formatPicBal(acctCurrentBal);
        wsRdRate = formatPicRate(rdRateVal);
        wsRdConv = padRight(wsDcConvention, 7);
        wsRdDays = formatPicDays(wsDaysInPeriod.intValueExact());
        wsRdInt = formatPicBal(wsInterestAmount);
        wsRdNewbal = formatPicBal(rdNewBal);

        interestReportLines.add(buildRptDetailLine());

        moveDisplayAmt(wsInterestAmount);
        System.out.println("  " + acctNumber + " " + acctType + " " + wsDcConvention + " " + wsDaysInPeriod.intValueExact() + " days " + wsDisplayAmt);
    }

    private void performTerminate() {
        System.out.println("================================================");
        System.out.println("  INTCALC Processing Complete");
        System.out.println("================================================");
        System.out.println("");
    }

    private long integerOfDate(String yyyymmdd) {
        try {
            if (yyyymmdd == null || yyyymmdd.length() != 8 || yyyymmdd.equals("00000000")) {
                return 0;
            }
            int y = Integer.parseInt(yyyymmdd.substring(0, 4));
            int m = Integer.parseInt(yyyymmdd.substring(4, 6));
            int d = Integer.parseInt(yyyymmdd.substring(6, 8));
            if (y == 0 || m == 0 || d == 0) return 0;
            LocalDate date = LocalDate.of(y, m, d);
            LocalDate epoch = LocalDate.of(1600, 12, 31);
            return java.time.temporal.ChronoUnit.DAYS.between(epoch, date);
        } catch (Exception e) {
            return 0;
        }
    }

    private String padRight(String s, int n) {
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

    private String padLeft(String s, int n) {
        if (s == null) s = "";
        if (s.length() >= n) return s.substring(s.length() - n);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < n - s.length(); i++) {
            sb.append(' ');
        }
        sb.append(s);
        return sb.toString();
    }

    // COBOL edited PIC $$$,$$$,$$$,$$9.99-
    private String formatPicBal(BigDecimal val) {
        if (val == null) val = BigDecimal.ZERO.setScale(2);
        boolean neg = val.signum() < 0;
        BigDecimal abs = val.abs();
        java.text.DecimalFormat df = new java.text.DecimalFormat("#,##0.00");
        String core = df.format(abs);
        String paddedCore = padLeft(core, 15);
        
        // Find first non-space character in paddedCore to place '$' right-aligned immediately adjacent
        int firstNonSpace = 0;
        while (firstNonSpace < paddedCore.length() && paddedCore.charAt(firstNonSpace) == ' ') {
            firstNonSpace++;
        }
        StringBuilder sb = new StringBuilder(paddedCore);
        if (firstNonSpace > 0) {
            sb.setCharAt(firstNonSpace - 1, '$');
        } else {
            sb.insert(0, '$');
        }
        if (neg) {
            sb.append('-');
        } else {
            sb.append(' ');
        }
        // Result width: paddedCore (15) + sign char (1) = 16 chars max, but let's match exact COBOL PIC $$$,$$$,$$$,$$9.99- spacing
        // In COBOL, PIC $$$,$$$,$$$,$$9.99- has 16 character positions. Let's format strictly to 16 chars.
        String res = sb.toString();
        if (res.length() > 16) {
            res = res.substring(res.length() - 16);
        } else if (res.length() < 16) {
            res = padLeft(res, 16);
        }
        return res;
    }

    // COBOL edited PIC Z9.999999
    private String formatPicRate(BigDecimal val) {
        if (val == null) val = BigDecimal.ZERO.setScale(6);
        java.text.DecimalFormat df = new java.text.DecimalFormat("0.000000");
        String formatted = df.format(val);
        // If leading digit is 0, COBOL Z9.999999 replaces leading zero with space
        if (formatted.startsWith("0")) {
            formatted = " " + formatted.substring(1);
        }
        return padLeft(formatted, 9);
    }

    // COBOL edited PIC ZZ,ZZ9
    private String formatPicDays(int days) {
        java.text.DecimalFormat df = new java.text.DecimalFormat("#,##0");
        String formatted = df.format(days);
        return padLeft(formatted, 6);
    }

    // COBOL edited PIC $$$,$$$,$$$,$$$,$$9.99- for total line
    private String formatPicTotal(BigDecimal val) {
        if (val == null) val = BigDecimal.ZERO.setScale(2);
        boolean neg = val.signum() < 0;
        BigDecimal abs = val.abs();
        java.text.DecimalFormat df = new java.text.DecimalFormat("#,##0.00");
        String core = df.format(abs);
        String paddedCore = padLeft(core, 20);
        int firstNonSpace = 0;
        while (firstNonSpace < paddedCore.length() && paddedCore.charAt(firstNonSpace) == ' ') {
            firstNonSpace++;
        }
        StringBuilder sb = new StringBuilder(paddedCore);
        if (firstNonSpace > 0) {
            sb.setCharAt(firstNonSpace - 1, '$');
        } else {
            sb.insert(0, '$');
        }
        if (neg) {
            sb.append('-');
        } else {
            sb.append(' ');
        }
        String res = sb.toString();
        if (res.length() > 21) {
            res = res.substring(res.length() - 21);
        } else if (res.length() < 21) {
            res = padLeft(res, 21);
        }
        return res;
    }

    private String formatPicCount(int count) {
        java.text.DecimalFormat df = new java.text.DecimalFormat("#,##0");
        String formatted = df.format(count);
        return padLeft(formatted, 6);
    }

    private void moveDisplayAmt(BigDecimal val) {
        wsDisplayAmt = formatPicBal(val);
    }

    private String buildRptHeader1() {
        return " " + padRight("INTEREST ACCRUAL REPORT", 50) + padRight("", 81);
    }

    private String buildRptHeader2() {
        StringBuilder sb = new StringBuilder(" ");
        for (int i = 0; i < 131; i++) sb.append("=");
        return sb.toString();
    }

    private String buildRptColHdr() {
        return " "
                + padRight("ACCOUNT         ", 16) + " "
                + padRight("TYPE", 4) + " "
                + padRight("BALANCE             ", 20) + " "
                + padRight("RATE      ", 10) + " "
                + padRight("CONV   ", 7) + " "
                + padRight("DAYS ", 5) + " "
                + padRight("INTEREST ACCRUED    ", 20) + " "
                + padRight("NEW BALANCE         ", 20) + " "
                + padRight("", 21);
    }

    private String buildRptFooter() {
        StringBuilder sb = new StringBuilder(" ");
        for (int i = 0; i < 131; i++) sb.append("-");
        return sb.toString();
    }

    private String buildRptDetailLine() {
        return " "
                + wsRdAcct + " "
                + wsRdType + " "
                + wsRdBal + " "
                + wsRdRate + "% "
                + wsRdConv + " "
                + wsRdDays + " "
                + wsRdInt + " "
                + wsRdNewbal + " ";
    }

    private String buildRptTotalLine() {
        return " "
                + padRight("TOTAL INTEREST ACCRUED:  ", 25)
                + wsRtTotal
                + "     "
                + padRight("ACCOUNTS PROCESSED: ", 20)
                + wsRtCount
                + padRight("", 33);
    }
}