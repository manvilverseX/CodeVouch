# CodeVouch C6 Blind Second-Annotator Packet — `INTCALC`

## Purpose & Blindness Rules
- This packet is prepared for an **independent second human engineer** per Contract **C6**.
- Annotator 1's extracted rules, line spans, and notes are **intentionally excluded** so your labels remain independent.
- Do **not** use AI/LLM tools, synthetic identities, or copy another annotator's file.
- **Authoritative Source Rule:** Label only what **executable COBOL statements** do. Treat COBOL comments strictly as claims to verify against executable code (note any comment-vs-code contradictions).
- **Module Focus:** Batch interest calculator with ACT/360, ACT/365, 30/360, compound schedule loop, tiered savings/checking rules, FUNCTION CURRENT-DATE, COMP-3 ACCTMAST.DAT I/O, and INTEREST.RPT output. Inspect executable ROUNDED / COMPUTE statements directly and treat comments only as claims to verify.

## Output Schema & Instructions
Fill out `INTCALC_annotator2_blank.json` (save under a new filename such as `eval/ground_truth/intcalc_annotator2.json`) and supply your real name in `annotator` and each rule's `labeled_by` list (`["<Your Name>"]`). Leave `agreed: false` until reconciliation.

Required fields per rule:
- `rule_id`: Provisional ID such as `GT-INTCALC-A2-001` (reconciled later)
- `module`: `"INTCALC"`
- `statement`: Concise description of the executable business rule
- `lines`: Non-empty list of 1-based physical spans `[{"file": "<filename>", "start": <int>, "end": <int>}]`
- `category`: One of `rounding | daycount | validation | tiering | status | io`
- `labeled_by`: `["<Your Name>"]`
- `agreed`: `false`
- `notes`: Optional observations (e.g., comment-vs-code contradictions, WORKING-STORAGE defaults)

## Complete Numbered Source & Copybooks (1-Based Physical Lines)

### `INTCALC.cbl` (`1`–`614`)
```cobol
0001:       ******************************************************************
0002:       * INTCALC.cbl - Interest Calculator
0003:       *
0004:       * Calculates compound interest using real banking day-count
0005:       * conventions. Banks don't just multiply by a rate - they
0006:       * use specific conventions that determine how many "days"
0007:       * are in a year and how interest accrues daily.
0008:       *
0009:       * Day-Count Conventions:
0010:       *   ACT/360 - Actual days, 360-day year (most commercial loans)
0011:       *   ACT/365 - Actual days, 365-day year (UK bonds, some CDs)
0012:       *   30/360  - 30 days/month, 360/year (US corporate bonds)
0013:       *
0014:       * COBOL LESSON: This program demonstrates:
0015:       * - COMPUTE for complex formulas
0016:       * - Packed decimal (COMP-3) for exact financial math
0017:       * - ROUNDED phrase for proper rounding
0018:       * - OCCURS DEPENDING ON for variable-length tables
0019:       * - Nested PERFORM loops
0020:       * - Day-count conventions used in real banking
0021:       ******************************************************************
0022: 
0023:        IDENTIFICATION DIVISION.
0024:        PROGRAM-ID.    INTCALC.
0025:        AUTHOR.        COBOL-BANKING-MASTERCLASS.
0026:        DATE-WRITTEN.  2026-03-29.
0027: 
0028:        ENVIRONMENT DIVISION.
0029: 
0030:        CONFIGURATION SECTION.
0031:        REPOSITORY.
0032:            FUNCTION ALL INTRINSIC.
0033: 
0034:        INPUT-OUTPUT SECTION.
0035:        FILE-CONTROL.
0036:            SELECT ACCOUNT-FILE
0037:                ASSIGN TO "ACCTMAST.DAT"
0038:                ORGANIZATION IS INDEXED
0039:                ACCESS MODE IS DYNAMIC
0040:                RECORD KEY IS ACCT-NUMBER
0041:                FILE STATUS IS WS-ACCT-FILE-STATUS.
0042: 
0043:            SELECT INTEREST-REPORT
0044:                ASSIGN TO "INTEREST.RPT"
0045:                ORGANIZATION IS LINE SEQUENTIAL
0046:                FILE STATUS IS WS-RPT-FILE-STATUS.
0047: 
0048:        DATA DIVISION.
0049: 
0050:        FILE SECTION.
0051: 
0052:        FD  ACCOUNT-FILE.
0053:        COPY ACCTREC.
0054: 
0055:        FD  INTEREST-REPORT.
0056:        01  RPT-LINE                      PIC X(132).
0057: 
0058:        WORKING-STORAGE SECTION.
0059: 
0060:        01  WS-FILE-STATUSES.
0061:            05  WS-ACCT-FILE-STATUS       PIC X(2).
0062:                88  WS-ACCT-OK            VALUE "00".
0063:                88  WS-ACCT-EOF           VALUE "10".
0064:            05  WS-RPT-FILE-STATUS        PIC X(2).
0065: 
0066:       *    ---- Interest Calculation Fields ----
0067:       *    COBOL LESSON: PIC S9(x)V9(y) COMP-3 is the gold
0068:       *    standard for financial arithmetic. S = signed,
0069:       *    V = implied decimal point, COMP-3 = packed decimal.
0070:       *    NEVER use COMP-1/COMP-2 (floating point) for money.
0071:        01  WS-INTEREST-FIELDS.
0072:            05  WS-PRINCIPAL              PIC S9(13)V99 COMP-3.
0073:            05  WS-ANNUAL-RATE            PIC S9(3)V9(8) COMP-3.
0074:            05  WS-DAILY-RATE             PIC S9(1)V9(12) COMP-3.
0075:            05  WS-PERIOD-RATE            PIC S9(3)V9(8) COMP-3.
0076:            05  WS-DAYS-IN-PERIOD         PIC S9(5) COMP-3.
0077:            05  WS-DAYS-IN-YEAR           PIC S9(3) COMP-3.
0078:            05  WS-INTEREST-AMOUNT        PIC S9(13)V99 COMP-3.
0079:            05  WS-ACCRUED-TOTAL          PIC S9(13)V99 COMP-3.
0080:            05  WS-COMPOUND-FACTOR        PIC S9(3)V9(12) COMP-3.
0081:            05  WS-DAILY-INTEREST         PIC S9(13)V9(6) COMP-3.
0082:            05  WS-RUNNING-BALANCE        PIC S9(13)V99 COMP-3.
0083: 
0084:       *    ---- Day Count Convention Fields ----
0085:        01  WS-DAYCOUNT.
0086:            05  WS-DC-CONVENTION          PIC X(7).
0087:                88  WS-DC-ACT-360        VALUE "ACT/360".
0088:                88  WS-DC-ACT-365        VALUE "ACT/365".
0089:                88  WS-DC-30-360         VALUE "30/360 ".
0090:            05  WS-DC-START-DATE          PIC 9(8).
0091:            05  WS-DC-START-R REDEFINES WS-DC-START-DATE.
0092:                10  WS-DC-START-YYYY      PIC 9(4).
0093:                10  WS-DC-START-MM        PIC 9(2).
0094:                10  WS-DC-START-DD        PIC 9(2).
0095:            05  WS-DC-END-DATE            PIC 9(8).
0096:            05  WS-DC-END-R REDEFINES WS-DC-END-DATE.
0097:                10  WS-DC-END-YYYY        PIC 9(4).
0098:                10  WS-DC-END-MM          PIC 9(2).
0099:                10  WS-DC-END-DD          PIC 9(2).
0100:            05  WS-DC-ACTUAL-DAYS         PIC S9(5) COMP-3.
0101:            05  WS-DC-30-360-DAYS         PIC S9(5) COMP-3.
0102:            05  WS-DC-D1                  PIC 9(2).
0103:            05  WS-DC-D2                  PIC 9(2).
0104:            05  WS-DC-M1                  PIC 9(2).
0105:            05  WS-DC-M2                  PIC 9(2).
0106:            05  WS-DC-Y1                  PIC 9(4).
0107:            05  WS-DC-Y2                  PIC 9(4).
0108: 
0109:       *    ---- Compound Interest Schedule ----
0110:       *    COBOL LESSON: OCCURS DEPENDING ON creates a
0111:       *    variable-length table. The actual number of
0112:       *    entries is determined at runtime. This is
0113:       *    COBOL's version of a dynamic array.
0114:        01  WS-SCHEDULE-CONTROL.
0115:            05  WS-NUM-PERIODS            PIC 9(3) VALUE ZEROS.
0116:            05  WS-PERIOD-IDX             PIC 9(3).
0117:            05  WS-MAX-PERIODS            PIC 9(3) VALUE 60.
0118: 
0119:        01  WS-INTEREST-SCHEDULE.
0120:            05  WS-SCHEDULE-ENTRY OCCURS 1 TO 60 TIMES
0121:                DEPENDING ON WS-NUM-PERIODS.
0122:                10  WS-SCHED-PERIOD       PIC 9(3).
0123:                10  WS-SCHED-START-BAL    PIC S9(13)V99 COMP-3.
0124:                10  WS-SCHED-INTEREST     PIC S9(13)V99 COMP-3.
0125:                10  WS-SCHED-END-BAL      PIC S9(13)V99 COMP-3.
0126:                10  WS-SCHED-RATE         PIC S9(3)V9(8) COMP-3.
0127:                10  WS-SCHED-DAYS         PIC 9(3).
0128: 
0129:       *    ---- Tier Rate Table ----
0130:       *    COBOL LESSON: Tiered interest rates are common in
0131:       *    banking. Savings accounts often pay higher rates on
0132:       *    higher balances. This table defines the tiers.
0133:        01  WS-TIER-TABLE.
0134:            05  WS-NUM-TIERS              PIC 9(1) VALUE 4.
0135:            05  WS-TIER-ENTRY.
0136:                10  WS-TIER-1.
0137:                    15  WS-TIER-MIN-1     PIC S9(13)V99 COMP-3
0138:                                          VALUE 0.
0139:                    15  WS-TIER-MAX-1     PIC S9(13)V99 COMP-3
0140:                                          VALUE 9999.99.
0141:                    15  WS-TIER-RATE-1    PIC S9(3)V9(6) COMP-3
0142:                                          VALUE 0.000100.
0143:                10  WS-TIER-2.
0144:                    15  WS-TIER-MIN-2     PIC S9(13)V99 COMP-3
0145:                                          VALUE 10000.00.
0146:                    15  WS-TIER-MAX-2     PIC S9(13)V99 COMP-3
0147:                                          VALUE 49999.99.
0148:                    15  WS-TIER-RATE-2    PIC S9(3)V9(6) COMP-3
0149:                                          VALUE 0.020000.
0150:                10  WS-TIER-3.
0151:                    15  WS-TIER-MIN-3     PIC S9(13)V99 COMP-3
0152:                                          VALUE 50000.00.
0153:                    15  WS-TIER-MAX-3     PIC S9(13)V99 COMP-3
0154:                                          VALUE 249999.99.
0155:                    15  WS-TIER-RATE-3    PIC S9(3)V9(6) COMP-3
0156:                                          VALUE 0.035000.
0157:                10  WS-TIER-4.
0158:                    15  WS-TIER-MIN-4     PIC S9(13)V99 COMP-3
0159:                                          VALUE 250000.00.
0160:                    15  WS-TIER-MAX-4     PIC S9(13)V99 COMP-3
0161:                                          VALUE 9999999999999.99.
0162:                    15  WS-TIER-RATE-4    PIC S9(3)V9(6) COMP-3
0163:                                          VALUE 0.048500.
0164: 
0165:       *    ---- Date Utilities ----
0166:        COPY DATEUTIL.
0167: 
0168:       *    ---- Processing Counters ----
0169:        01  WS-COUNTERS.
0170:            05  WS-ACCTS-PROCESSED        PIC 9(7) VALUE ZEROS.
0171:            05  WS-TOTAL-INT-ACCRUED      PIC S9(15)V99 COMP-3
0172:                                          VALUE ZEROS.
0173: 
0174:       *    ---- Report Fields ----
0175:        01  WS-RPT-HEADER-1.
0176:            05  FILLER PIC X(1)  VALUE SPACES.
0177:            05  FILLER PIC X(50) VALUE
0178:                "INTEREST ACCRUAL REPORT".
0179:            05  FILLER PIC X(81) VALUE SPACES.
0180: 
0181:        01  WS-RPT-HEADER-2.
0182:            05  FILLER PIC X(1)  VALUE SPACES.
0183:            05  FILLER PIC X(131) VALUE ALL "=".
0184: 
0185:        01  WS-RPT-COL-HDR.
0186:            05  FILLER PIC X(1)  VALUE SPACES.
0187:            05  FILLER PIC X(16) VALUE "ACCOUNT         ".
0188:            05  FILLER PIC X(1)  VALUE SPACES.
0189:            05  FILLER PIC X(4)  VALUE "TYPE".
0190:            05  FILLER PIC X(1)  VALUE SPACES.
0191:            05  FILLER PIC X(20) VALUE "BALANCE             ".
0192:            05  FILLER PIC X(1)  VALUE SPACES.
0193:            05  FILLER PIC X(10) VALUE "RATE      ".
0194:            05  FILLER PIC X(1)  VALUE SPACES.
0195:            05  FILLER PIC X(7)  VALUE "CONV   ".
0196:            05  FILLER PIC X(1)  VALUE SPACES.
0197:            05  FILLER PIC X(5)  VALUE "DAYS ".
0198:            05  FILLER PIC X(1)  VALUE SPACES.
0199:            05  FILLER PIC X(20) VALUE "INTEREST ACCRUED    ".
0200:            05  FILLER PIC X(1)  VALUE SPACES.
0201:            05  FILLER PIC X(20) VALUE "NEW BALANCE         ".
0202:            05  FILLER PIC X(21) VALUE SPACES.
0203: 
0204:        01  WS-RPT-DETAIL.
0205:            05  FILLER PIC X(1)  VALUE SPACES.
0206:            05  WS-RD-ACCT PIC X(16).
0207:            05  FILLER PIC X(1)  VALUE SPACES.
0208:            05  WS-RD-TYPE PIC X(4).
0209:            05  FILLER PIC X(1)  VALUE SPACES.
0210:            05  WS-RD-BAL  PIC $$$,$$$,$$$,$$9.99-.
0211:            05  FILLER PIC X(1)  VALUE SPACES.
0212:            05  WS-RD-RATE PIC Z9.999999.
0213:            05  FILLER PIC X(1)  VALUE "%".
0214:            05  FILLER PIC X(1)  VALUE SPACES.
0215:            05  WS-RD-CONV PIC X(7).
0216:            05  FILLER PIC X(1)  VALUE SPACES.
0217:            05  WS-RD-DAYS PIC ZZ,ZZ9.
0218:            05  FILLER PIC X(1)  VALUE SPACES.
0219:            05  WS-RD-INT  PIC $$$,$$$,$$$,$$9.99-.
0220:            05  FILLER PIC X(1)  VALUE SPACES.
0221:            05  WS-RD-NEWBAL PIC $$$,$$$,$$$,$$9.99-.
0222:            05  FILLER PIC X(1)  VALUE SPACES.
0223: 
0224:        01  WS-RPT-FOOTER.
0225:            05  FILLER PIC X(1)  VALUE SPACES.
0226:            05  FILLER PIC X(131) VALUE ALL "-".
0227: 
0228:        01  WS-RPT-TOTAL-LINE.
0229:            05  FILLER PIC X(1)  VALUE SPACES.
0230:            05  FILLER PIC X(25) VALUE "TOTAL INTEREST ACCRUED:  ".
0231:            05  WS-RT-TOTAL PIC $$$,$$$,$$$,$$$,$$9.99-.
0232:            05  FILLER PIC X(5)  VALUE SPACES.
0233:            05  FILLER PIC X(20) VALUE "ACCOUNTS PROCESSED: ".
0234:            05  WS-RT-COUNT PIC ZZ,ZZ9.
0235:            05  FILLER PIC X(33) VALUE SPACES.
0236: 
0237:       *    ---- Display Fields ----
0238:        01  WS-DISPLAY-AMT               PIC $$$,$$$,$$$,$$9.99-.
0239:        01  WS-DISPLAY-RATE              PIC Z9.999999.
0240:        01  WS-EOF-FLAG                  PIC X(1) VALUE "N".
0241:            88  WS-END-OF-FILE           VALUE "Y".
0242: 
0243:        PROCEDURE DIVISION.
0244: 
0245:       ******************************************************************
0246:       * MAIN CONTROL
0247:       ******************************************************************
0248:        0000-MAIN-CONTROL.
0249:            PERFORM 1000-INITIALIZE
0250:            PERFORM 2000-DEMONSTRATE-CONVENTIONS
0251:            PERFORM 3000-PROCESS-ACCOUNTS
0252:            PERFORM 9000-TERMINATE
0253:            STOP RUN
0254:            .
0255: 
0256:       ******************************************************************
0257:       * INITIALIZATION
0258:       ******************************************************************
0259:        1000-INITIALIZE.
0260:            DISPLAY "================================================"
0261:            DISPLAY "  INTCALC - Interest Calculator"
0262:            DISPLAY "  COBOL Banking Masterclass"
0263:            DISPLAY "================================================"
0264:            DISPLAY SPACES
0265: 
0266:            MOVE FUNCTION CURRENT-DATE(1:8)
0267:                TO WS-CURRENT-DATE-INT
0268: 
0269:            DISPLAY "Calculation Date: "
0270:                    WS-CURRENT-MM "/" WS-CURRENT-DD "/"
0271:                    WS-CURRENT-YYYY
0272:            DISPLAY SPACES
0273:            .
0274: 
0275:       ******************************************************************
0276:       * DEMONSTRATE DAY-COUNT CONVENTIONS
0277:       *
0278:       * Shows how the same date range produces different day counts
0279:       * depending on the convention. This directly affects how much
0280:       * interest you pay or earn.
0281:       ******************************************************************
0282:        2000-DEMONSTRATE-CONVENTIONS.
0283:            DISPLAY "================================================"
0284:            DISPLAY "  Day-Count Convention Demonstration"
0285:            DISPLAY "================================================"
0286:            DISPLAY SPACES
0287:            DISPLAY "  Same dates, different conventions = different"
0288:            DISPLAY "  interest amounts. This is real banking math."
0289:            DISPLAY SPACES
0290: 
0291:       *    Example: Jan 31 to Mar 1 (crossing Feb)
0292:            MOVE 20260131 TO WS-DC-START-DATE
0293:            MOVE 20260301 TO WS-DC-END-DATE
0294: 
0295:            DISPLAY "  Period: 01/31/2026 to 03/01/2026"
0296:            DISPLAY "  Principal: $100,000.00  Rate: 5.00%"
0297:            DISPLAY SPACES
0298: 
0299:       *    ---- ACT/360 ----
0300:            SET WS-DC-ACT-360 TO TRUE
0301:            PERFORM 2100-CALC-ACTUAL-DAYS
0302:            MOVE 360 TO WS-DAYS-IN-YEAR
0303:            COMPUTE WS-INTEREST-AMOUNT ROUNDED =
0304:                100000.00 * 0.05 * WS-DC-ACTUAL-DAYS / 360
0305:            MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
0306:            DISPLAY "  ACT/360: " WS-DC-ACTUAL-DAYS
0307:                    " actual days / 360 = " WS-DISPLAY-AMT
0308: 
0309:       *    ---- ACT/365 ----
0310:            SET WS-DC-ACT-365 TO TRUE
0311:            PERFORM 2100-CALC-ACTUAL-DAYS
0312:            MOVE 365 TO WS-DAYS-IN-YEAR
0313:            COMPUTE WS-INTEREST-AMOUNT ROUNDED =
0314:                100000.00 * 0.05 * WS-DC-ACTUAL-DAYS / 365
0315:            MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
0316:            DISPLAY "  ACT/365: " WS-DC-ACTUAL-DAYS
0317:                    " actual days / 365 = " WS-DISPLAY-AMT
0318: 
0319:       *    ---- 30/360 ----
0320:            SET WS-DC-30-360 TO TRUE
0321:            PERFORM 2200-CALC-30-360-DAYS
0322:            MOVE 360 TO WS-DAYS-IN-YEAR
0323:            COMPUTE WS-INTEREST-AMOUNT ROUNDED =
0324:                100000.00 * 0.05 * WS-DC-30-360-DAYS / 360
0325:            MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
0326:            DISPLAY "  30/360:  " WS-DC-30-360-DAYS
0327:                    " calculated days / 360 = " WS-DISPLAY-AMT
0328: 
0329:            DISPLAY SPACES
0330:            DISPLAY "  Notice how ACT/360 yields more interest than"
0331:            DISPLAY "  ACT/365 - banks prefer it for loans (borrower"
0332:            DISPLAY "  pays more). 30/360 smooths out month lengths."
0333:            DISPLAY SPACES
0334: 
0335:       *    ---- Compound Interest Demo ----
0336:            DISPLAY "================================================"
0337:            DISPLAY "  Compound Interest Schedule (Monthly, 12 months)"
0338:            DISPLAY "================================================"
0339:            DISPLAY SPACES
0340: 
0341:            MOVE 100000.00 TO WS-PRINCIPAL
0342:            MOVE 0.048500   TO WS-ANNUAL-RATE
0343:            MOVE 12          TO WS-NUM-PERIODS
0344:            MOVE WS-PRINCIPAL TO WS-RUNNING-BALANCE
0345: 
0346:            DISPLAY "  Principal: $100,000.00  Rate: 4.85% APY"
0347:            DISPLAY "  Compounding: Monthly"
0348:            DISPLAY SPACES
0349:            DISPLAY "  Period  Start Balance     Interest     "
0350:                    "  End Balance"
0351:            DISPLAY "  ------  ----------------  -----------  "
0352:                    "  ----------------"
0353: 
0354:       *    COBOL LESSON: COMPUTE can handle complex formulas.
0355:       *    The ROUNDED phrase ensures proper banker's rounding
0356:       *    (round half to even), which is different from
0357:       *    standard rounding and prevents systematic bias.
0358:            PERFORM VARYING WS-PERIOD-IDX FROM 1 BY 1
0359:                UNTIL WS-PERIOD-IDX > WS-NUM-PERIODS
0360: 
0361:                MOVE WS-PERIOD-IDX TO WS-SCHED-PERIOD(WS-PERIOD-IDX)
0362:                MOVE WS-RUNNING-BALANCE
0363:                    TO WS-SCHED-START-BAL(WS-PERIOD-IDX)
0364: 
0365:       *        Monthly interest = balance * (annual rate / 12)
0366:                COMPUTE WS-INTEREST-AMOUNT ROUNDED =
0367:                    WS-RUNNING-BALANCE * (WS-ANNUAL-RATE / 12)
0368:                MOVE WS-INTEREST-AMOUNT
0369:                    TO WS-SCHED-INTEREST(WS-PERIOD-IDX)
0370: 
0371:       *        Add interest to running balance (compound)
0372:                ADD WS-INTEREST-AMOUNT TO WS-RUNNING-BALANCE
0373:                MOVE WS-RUNNING-BALANCE
0374:                    TO WS-SCHED-END-BAL(WS-PERIOD-IDX)
0375: 
0376:                DISPLAY "  " WS-PERIOD-IDX "      "
0377:                    WS-SCHED-START-BAL(WS-PERIOD-IDX) "    "
0378:                    WS-SCHED-INTEREST(WS-PERIOD-IDX) "    "
0379:                    WS-SCHED-END-BAL(WS-PERIOD-IDX)
0380:            END-PERFORM
0381: 
0382:            COMPUTE WS-INTEREST-AMOUNT =
0383:                WS-RUNNING-BALANCE - WS-PRINCIPAL
0384:            MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
0385:            DISPLAY SPACES
0386:            DISPLAY "  Total Interest Earned: " WS-DISPLAY-AMT
0387:            MOVE WS-RUNNING-BALANCE TO WS-DISPLAY-AMT
0388:            DISPLAY "  Final Balance:        " WS-DISPLAY-AMT
0389:            DISPLAY SPACES
0390:            .
0391: 
0392:       ******************************************************************
0393:       * CALCULATE ACTUAL DAYS BETWEEN TWO DATES
0394:       *
0395:       * COBOL LESSON: FUNCTION INTEGER-OF-DATE converts a
0396:       * Gregorian date (YYYYMMDD) to a Julian day number.
0397:       * Subtracting two Julian day numbers gives you the
0398:       * actual days between them. Simple and elegant.
0399:       ******************************************************************
0400:        2100-CALC-ACTUAL-DAYS.
0401:            COMPUTE WS-DC-ACTUAL-DAYS =
0402:                FUNCTION INTEGER-OF-DATE(WS-DC-END-DATE) -
0403:                FUNCTION INTEGER-OF-DATE(WS-DC-START-DATE)
0404:            .
0405: 
0406:       ******************************************************************
0407:       * CALCULATE 30/360 DAYS
0408:       *
0409:       * The 30/360 convention assumes every month has 30 days
0410:       * and every year has 360 days. This creates a "standardized"
0411:       * day count that simplifies interest calculations.
0412:       *
0413:       * US 30/360 rules:
0414:       * - If D1 = 31, set D1 = 30
0415:       * - If D1 = 30 and D2 = 31, set D2 = 30
0416:       * - Days = (Y2-Y1)*360 + (M2-M1)*30 + (D2-D1)
0417:       ******************************************************************
0418:        2200-CALC-30-360-DAYS.
0419:            MOVE WS-DC-START-DD   TO WS-DC-D1
0420:            MOVE WS-DC-END-DD     TO WS-DC-D2
0421:            MOVE WS-DC-START-MM   TO WS-DC-M1
0422:            MOVE WS-DC-END-MM     TO WS-DC-M2
0423:            MOVE WS-DC-START-YYYY TO WS-DC-Y1
0424:            MOVE WS-DC-END-YYYY   TO WS-DC-Y2
0425: 
0426:       *    Apply 30/360 adjustment rules
0427:            IF WS-DC-D1 = 31
0428:                MOVE 30 TO WS-DC-D1
0429:            END-IF
0430:            IF WS-DC-D1 = 30 AND WS-DC-D2 = 31
0431:                MOVE 30 TO WS-DC-D2
0432:            END-IF
0433: 
0434:       *    Calculate days
0435:            COMPUTE WS-DC-30-360-DAYS =
0436:                (WS-DC-Y2 - WS-DC-Y1) * 360
0437:              + (WS-DC-M2 - WS-DC-M1) * 30
0438:              + (WS-DC-D2 - WS-DC-D1)
0439:            .
0440: 
0441:       ******************************************************************
0442:       * PROCESS ALL ACCOUNTS - Calculate interest for each
0443:       ******************************************************************
0444:        3000-PROCESS-ACCOUNTS.
0445:            DISPLAY "================================================"
0446:            DISPLAY "  Processing Interest for All Accounts"
0447:            DISPLAY "================================================"
0448:            DISPLAY SPACES
0449: 
0450:            OPEN I-O ACCOUNT-FILE
0451:            IF WS-ACCT-FILE-STATUS NOT = "00"
0452:                DISPLAY "Cannot open Account Master File"
0453:                DISPLAY "Status: " WS-ACCT-FILE-STATUS
0454:                EXIT PARAGRAPH
0455:            END-IF
0456: 
0457:            OPEN OUTPUT INTEREST-REPORT
0458:            WRITE RPT-LINE FROM WS-RPT-HEADER-1
0459:            WRITE RPT-LINE FROM WS-RPT-HEADER-2
0460:            WRITE RPT-LINE FROM WS-RPT-COL-HDR
0461:            WRITE RPT-LINE FROM WS-RPT-HEADER-2
0462: 
0463:            MOVE "N" TO WS-EOF-FLAG
0464:            MOVE LOW-VALUES TO ACCT-NUMBER
0465:            START ACCOUNT-FILE KEY NOT < ACCT-NUMBER
0466:                INVALID KEY
0467:                    DISPLAY "No accounts in file"
0468:                    CLOSE ACCOUNT-FILE
0469:                    CLOSE INTEREST-REPORT
0470:                    EXIT PARAGRAPH
0471:            END-START
0472: 
0473:            PERFORM UNTIL WS-END-OF-FILE
0474:                READ ACCOUNT-FILE NEXT
0475:                    AT END
0476:                        SET WS-END-OF-FILE TO TRUE
0477:                    NOT AT END
0478:                        PERFORM 3100-CALC-ACCOUNT-INTEREST
0479:                END-READ
0480:            END-PERFORM
0481: 
0482:       *    Write report totals
0483:            WRITE RPT-LINE FROM WS-RPT-FOOTER
0484:            MOVE WS-TOTAL-INT-ACCRUED TO WS-RT-TOTAL
0485:            MOVE WS-ACCTS-PROCESSED   TO WS-RT-COUNT
0486:            WRITE RPT-LINE FROM WS-RPT-TOTAL-LINE
0487: 
0488:            CLOSE ACCOUNT-FILE
0489:            CLOSE INTEREST-REPORT
0490: 
0491:            DISPLAY SPACES
0492:            DISPLAY "Interest processing complete."
0493:            DISPLAY "Accounts processed: " WS-ACCTS-PROCESSED
0494:            MOVE WS-TOTAL-INT-ACCRUED TO WS-DISPLAY-AMT
0495:            DISPLAY "Total interest:     " WS-DISPLAY-AMT
0496:            DISPLAY SPACES
0497:            .
0498: 
0499:       ******************************************************************
0500:       * CALCULATE INTEREST FOR ONE ACCOUNT
0501:       *
0502:       * Determines the appropriate day-count convention based on
0503:       * account type and calculates accrued interest.
0504:       ******************************************************************
0505:        3100-CALC-ACCOUNT-INTEREST.
0506:       *    Skip accounts that don't earn interest
0507:            IF ACCT-INTEREST-RATE = ZEROS
0508:                EXIT PARAGRAPH
0509:            END-IF
0510: 
0511:       *    Skip closed accounts
0512:            IF ACCT-CLOSED
0513:                EXIT PARAGRAPH
0514:            END-IF
0515: 
0516:            ADD 1 TO WS-ACCTS-PROCESSED
0517: 
0518:       *    Determine day-count convention by account type
0519:       *    COBOL LESSON: Different product types use different
0520:       *    conventions. This is real banking practice.
0521:            EVALUATE TRUE
0522:                WHEN ACCT-IS-CHECKING
0523:                WHEN ACCT-IS-SAVINGS
0524:                    SET WS-DC-ACT-365 TO TRUE
0525:                    MOVE "ACT/365" TO WS-DC-CONVENTION
0526:                WHEN ACCT-IS-MONEY-MARKET
0527:                WHEN ACCT-IS-CD
0528:                    SET WS-DC-ACT-360 TO TRUE
0529:                    MOVE "ACT/360" TO WS-DC-CONVENTION
0530:                WHEN ACCT-IS-LOAN
0531:                WHEN ACCT-IS-MORTGAGE
0532:                    SET WS-DC-30-360 TO TRUE
0533:                    MOVE "30/360 " TO WS-DC-CONVENTION
0534:                WHEN OTHER
0535:                    SET WS-DC-ACT-365 TO TRUE
0536:                    MOVE "ACT/365" TO WS-DC-CONVENTION
0537:            END-EVALUATE
0538: 
0539:       *    Calculate days since last statement
0540:            IF ACCT-LAST-STMT-DATE > ZEROS
0541:                MOVE ACCT-LAST-STMT-DATE TO WS-DC-START-DATE
0542:            ELSE
0543:                MOVE ACCT-OPEN-DATE TO WS-DC-START-DATE
0544:            END-IF
0545:            MOVE WS-CURRENT-DATE-INT TO WS-DC-END-DATE
0546: 
0547:       *    Get day count based on convention
0548:            EVALUATE TRUE
0549:                WHEN WS-DC-ACT-360
0550:                WHEN WS-DC-ACT-365
0551:                    PERFORM 2100-CALC-ACTUAL-DAYS
0552:                    MOVE WS-DC-ACTUAL-DAYS TO WS-DAYS-IN-PERIOD
0553:                WHEN WS-DC-30-360
0554:                    PERFORM 2200-CALC-30-360-DAYS
0555:                    MOVE WS-DC-30-360-DAYS TO WS-DAYS-IN-PERIOD
0556:            END-EVALUATE
0557: 
0558:       *    Set year basis
0559:            IF WS-DC-ACT-365
0560:                MOVE 365 TO WS-DAYS-IN-YEAR
0561:            ELSE
0562:                MOVE 360 TO WS-DAYS-IN-YEAR
0563:            END-IF
0564: 
0565:       *    Calculate daily interest accrual
0566:       *    Interest = Principal * Rate * Days / Year Basis
0567:            MOVE ACCT-INTEREST-RATE TO WS-ANNUAL-RATE
0568:            MOVE ACCT-CURRENT-BAL   TO WS-PRINCIPAL
0569: 
0570:            IF WS-PRINCIPAL > ZEROS AND WS-DAYS-IN-PERIOD > ZEROS
0571:                COMPUTE WS-INTEREST-AMOUNT ROUNDED =
0572:                    WS-PRINCIPAL
0573:                    * WS-ANNUAL-RATE
0574:                    * WS-DAYS-IN-PERIOD
0575:                    / WS-DAYS-IN-YEAR
0576:            ELSE
0577:                MOVE ZEROS TO WS-INTEREST-AMOUNT
0578:            END-IF
0579: 
0580:       *    Update account accrued interest
0581:            ADD WS-INTEREST-AMOUNT TO ACCT-ACCRUED-INT
0582:            ADD WS-INTEREST-AMOUNT TO WS-TOTAL-INT-ACCRUED
0583: 
0584:       *    Write report detail
0585:            MOVE SPACES TO WS-RPT-DETAIL
0586:            MOVE ACCT-NUMBER        TO WS-RD-ACCT
0587:            MOVE ACCT-TYPE          TO WS-RD-TYPE
0588:            MOVE ACCT-CURRENT-BAL   TO WS-RD-BAL
0589:            COMPUTE WS-RD-RATE = WS-ANNUAL-RATE * 100
0590:            MOVE WS-DC-CONVENTION   TO WS-RD-CONV
0591:            MOVE WS-DAYS-IN-PERIOD  TO WS-RD-DAYS
0592:            MOVE WS-INTEREST-AMOUNT TO WS-RD-INT
0593:            COMPUTE WS-RD-NEWBAL =
0594:                ACCT-CURRENT-BAL + WS-INTEREST-AMOUNT
0595:            WRITE RPT-LINE FROM WS-RPT-DETAIL
0596: 
0597:       *    Display to console
0598:            MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
0599:            DISPLAY "  " ACCT-NUMBER " "
0600:                    ACCT-TYPE " "
0601:                    WS-DC-CONVENTION " "
0602:                    WS-DAYS-IN-PERIOD " days "
0603:                    WS-DISPLAY-AMT
0604:            .
0605: 
0606:       ******************************************************************
0607:       * TERMINATION
0608:       ******************************************************************
0609:        9000-TERMINATE.
0610:            DISPLAY "================================================"
0611:            DISPLAY "  INTCALC Processing Complete"
0612:            DISPLAY "================================================"
0613:            DISPLAY SPACES
0614:            .
```

### `ACCTREC.cpy` (`1`–`123`)
```cobol
0001:       ******************************************************************
0002:       * ACCTREC.cpy - Account Master Record Layout
0003:       *
0004:       * This copybook defines the account master record used across
0005:       * all programs. In real banking systems, copybooks like this
0006:       * are maintained by a data administration team and shared
0007:       * across hundreds of programs.
0008:       *
0009:       * COBOL LESSON: Copybooks are the original "shared types."
0010:       * The COPY statement pulls this into any program that needs
0011:       * it, ensuring consistent data layouts across the system.
0012:       * REPLACE allows customizing prefixes per program.
0013:       ******************************************************************
0014: 
0015:        01  ACCOUNT-MASTER-RECORD.
0016:       *    ---- Account Identification ----
0017:            05  ACCT-NUMBER                PIC X(16).
0018:            05  ACCT-NUMBER-R REDEFINES ACCT-NUMBER.
0019:       *        COBOL LESSON: REDEFINES lets you view the same
0020:       *        memory differently. Here we break the account
0021:       *        number into its components without extra storage.
0022:                10  ACCT-BANK-CODE        PIC X(4).
0023:                10  ACCT-BRANCH-CODE      PIC X(4).
0024:                10  ACCT-SEQUENCE         PIC 9(7).
0025:                10  ACCT-CHECK-DIGIT      PIC 9(1).
0026: 
0027:       *    ---- Account Classification ----
0028:            05  ACCT-TYPE                  PIC X(2).
0029:       *        COBOL LESSON: 88-level condition names make code
0030:       *        read like English. Instead of IF ACCT-TYPE = "CH"
0031:       *        you write IF ACCT-IS-CHECKING. Self-documenting.
0032:                88  ACCT-IS-CHECKING       VALUE "CH".
0033:                88  ACCT-IS-SAVINGS        VALUE "SV".
0034:                88  ACCT-IS-MONEY-MARKET   VALUE "MM".
0035:                88  ACCT-IS-CD             VALUE "CD".
0036:                88  ACCT-IS-LOAN           VALUE "LN".
0037:                88  ACCT-IS-MORTGAGE       VALUE "MG".
0038:                88  ACCT-IS-CREDIT-CARD    VALUE "CC".
0039:                88  ACCT-TYPE-VALID        VALUE "CH" "SV" "MM"
0040:                                                 "CD" "LN" "MG"
0041:                                                 "CC".
0042:            05  ACCT-STATUS                PIC X(1).
0043:                88  ACCT-ACTIVE            VALUE "A".
0044:                88  ACCT-CLOSED            VALUE "C".
0045:                88  ACCT-FROZEN            VALUE "F".
0046:                88  ACCT-DORMANT           VALUE "D".
0047:                88  ACCT-STATUS-VALID      VALUE "A" "C" "F" "D".
0048: 
0049:       *    ---- Customer Information ----
0050:            05  ACCT-CUSTOMER-INFO.
0051:                10  ACCT-CUST-ID           PIC X(12).
0052:                10  ACCT-CUST-NAME.
0053:                    15  ACCT-LAST-NAME     PIC X(30).
0054:                    15  ACCT-FIRST-NAME    PIC X(20).
0055:                    15  ACCT-MIDDLE-INIT   PIC X(1).
0056:                10  ACCT-CUST-SSN          PIC X(11).
0057:       *            SSN stored as XXX-XX-XXXX format
0058:                10  ACCT-CUST-DOB          PIC 9(8).
0059:       *            Date stored as YYYYMMDD - standard mainframe format
0060:                10  ACCT-CUST-PHONE        PIC X(14).
0061:                10  ACCT-CUST-EMAIL        PIC X(60).
0062: 
0063:       *    ---- Address Block ----
0064:            05  ACCT-ADDRESS.
0065:                10  ACCT-ADDR-LINE1        PIC X(40).
0066:                10  ACCT-ADDR-LINE2        PIC X(40).
0067:                10  ACCT-ADDR-CITY         PIC X(30).
0068:                10  ACCT-ADDR-STATE        PIC X(2).
0069:                10  ACCT-ADDR-ZIP          PIC X(10).
0070: 
0071:       *    ---- Financial Data ----
0072:       *        COBOL LESSON: COMP-3 (packed decimal) stores two
0073:       *        digits per byte plus a sign nibble. PIC S9(13)V99
0074:       *        means: signed, 13 integer digits, 2 decimal places.
0075:       *        This is EXACT arithmetic - no floating point errors.
0076:       *        Banks NEVER use floating point for money.
0077:            05  ACCT-FINANCIAL-DATA.
0078:                10  ACCT-CURRENT-BAL       PIC S9(13)V99 COMP-3.
0079:                10  ACCT-AVAILABLE-BAL      PIC S9(13)V99 COMP-3.
0080:                10  ACCT-PENDING-BAL        PIC S9(13)V99 COMP-3.
0081:                10  ACCT-HOLD-AMOUNT        PIC S9(13)V99 COMP-3.
0082:                10  ACCT-CREDIT-LIMIT       PIC S9(13)V99 COMP-3.
0083:                10  ACCT-INTEREST-RATE      PIC S9(3)V9(6) COMP-3.
0084:                10  ACCT-ACCRUED-INT        PIC S9(13)V99 COMP-3.
0085:                10  ACCT-YTD-INTEREST       PIC S9(13)V99 COMP-3.
0086:                10  ACCT-YTD-FEES           PIC S9(11)V99 COMP-3.
0087:                10  ACCT-OVERDRAFT-LIMIT    PIC S9(11)V99 COMP-3.
0088:                10  ACCT-MIN-BALANCE        PIC S9(11)V99 COMP-3.
0089: 
0090:       *    ---- Date Tracking ----
0091:            05  ACCT-DATES.
0092:                10  ACCT-OPEN-DATE         PIC 9(8).
0093:                10  ACCT-CLOSE-DATE        PIC 9(8).
0094:                10  ACCT-LAST-TXN-DATE     PIC 9(8).
0095:                10  ACCT-LAST-STMT-DATE    PIC 9(8).
0096:                10  ACCT-MATURITY-DATE     PIC 9(8).
0097:                10  ACCT-NEXT-REVIEW       PIC 9(8).
0098: 
0099:       *    ---- Activity Counters ----
0100:       *        COBOL LESSON: COMP (pure binary) is used for
0101:       *        counters and indices where exact decimal math
0102:       *        isn't needed. It's faster for arithmetic.
0103:            05  ACCT-ACTIVITY.
0104:                10  ACCT-TXN-COUNT-MTD     PIC 9(7) COMP.
0105:                10  ACCT-TXN-COUNT-YTD     PIC 9(9) COMP.
0106:                10  ACCT-NSF-COUNT-YTD     PIC 9(3) COMP.
0107:                10  ACCT-OD-COUNT-YTD      PIC 9(3) COMP.
0108: 
0109:       *    ---- Flags and Indicators ----
0110:            05  ACCT-FLAGS.
0111:                10  ACCT-STMT-FLAG         PIC X(1).
0112:                    88  ACCT-STMT-PAPER    VALUE "P".
0113:                    88  ACCT-STMT-ELECTRONIC VALUE "E".
0114:                    88  ACCT-STMT-BOTH     VALUE "B".
0115:                10  ACCT-OD-PROTECT-FLAG   PIC X(1).
0116:                    88  ACCT-OD-PROTECTED  VALUE "Y".
0117:                10  ACCT-ESCHEAT-FLAG      PIC X(1).
0118:                    88  ACCT-ESCHEAT-RISK  VALUE "Y".
0119:                10  ACCT-VIP-FLAG          PIC X(1).
0120:                    88  ACCT-IS-VIP        VALUE "Y".
0121:                10  ACCT-FILLER            PIC X(20).
0122:       *            Reserved for future use - standard practice
0123:       *            in mainframe systems to avoid file rebuilds
```

### `DATEUTIL.cpy` (`1`–`93`)
```cobol
0001:       ******************************************************************
0002:       * DATEUTIL.cpy - Date Handling Utilities
0003:       *
0004:       * Date arithmetic in COBOL is notoriously tricky. Before
0005:       * intrinsic functions were added, programmers wrote their
0006:       * own leap year checks and Julian date converters. Y2K was
0007:       * a massive effort precisely because of how dates were stored.
0008:       *
0009:       * COBOL LESSON: The FUNCTION keyword accesses intrinsic
0010:       * functions added in COBOL-85 and expanded in COBOL-2002.
0011:       * INTEGER-OF-DATE converts YYYYMMDD to a Julian day number
0012:       * for easy date arithmetic.
0013:       ******************************************************************
0014: 
0015:        01  WS-DATE-WORK-AREAS.
0016:            05  WS-CURRENT-DATE-FULL.
0017:                10  WS-CURRENT-YYYY       PIC 9(4).
0018:                10  WS-CURRENT-MM         PIC 9(2).
0019:                10  WS-CURRENT-DD         PIC 9(2).
0020:            05  WS-CURRENT-DATE-INT REDEFINES
0021:                WS-CURRENT-DATE-FULL      PIC 9(8).
0022: 
0023:            05  WS-CURRENT-TIME-FULL.
0024:                10  WS-CURRENT-HH         PIC 9(2).
0025:                10  WS-CURRENT-MI         PIC 9(2).
0026:                10  WS-CURRENT-SS         PIC 9(2).
0027:                10  WS-CURRENT-HS         PIC 9(2).
0028: 
0029:            05  WS-WORK-DATE-1            PIC 9(8).
0030:            05  WS-WORK-DATE-2            PIC 9(8).
0031:            05  WS-JULIAN-1               PIC 9(7).
0032:            05  WS-JULIAN-2               PIC 9(7).
0033:            05  WS-DAYS-BETWEEN           PIC S9(5) COMP-3.
0034: 
0035:       *    ---- Days in Month Table ----
0036:       *    COBOL LESSON: OCCURS creates an array (table).
0037:       *    This table holds the number of days in each month.
0038:            05  WS-DAYS-IN-MONTHS.
0039:                10  FILLER PIC 9(2) VALUE 31.
0040:                10  FILLER PIC 9(2) VALUE 28.
0041:                10  FILLER PIC 9(2) VALUE 31.
0042:                10  FILLER PIC 9(2) VALUE 30.
0043:                10  FILLER PIC 9(2) VALUE 31.
0044:                10  FILLER PIC 9(2) VALUE 30.
0045:                10  FILLER PIC 9(2) VALUE 31.
0046:                10  FILLER PIC 9(2) VALUE 31.
0047:                10  FILLER PIC 9(2) VALUE 30.
0048:                10  FILLER PIC 9(2) VALUE 31.
0049:                10  FILLER PIC 9(2) VALUE 30.
0050:                10  FILLER PIC 9(2) VALUE 31.
0051:            05  WS-DAYS-TABLE REDEFINES WS-DAYS-IN-MONTHS.
0052:                10  WS-DAYS-IN-MONTH      PIC 9(2)
0053:                                           OCCURS 12 TIMES.
0054: 
0055:       *    ---- Leap Year Work Fields ----
0056:            05  WS-LEAP-YEAR-FLAG         PIC X(1).
0057:                88  WS-IS-LEAP-YEAR       VALUE "Y".
0058:                88  WS-NOT-LEAP-YEAR      VALUE "N".
0059:            05  WS-WORK-YEAR              PIC 9(4).
0060:            05  WS-WORK-MONTH             PIC 9(2).
0061:            05  WS-WORK-DAY               PIC 9(2).
0062:            05  WS-YEAR-DAYS              PIC 9(3).
0063: 
0064:       *    ---- Day Count Convention ----
0065:       *    Used in interest calculations - different conventions
0066:       *    for different product types
0067:            05  WS-DAY-COUNT-CONV         PIC X(7).
0068:                88  WS-ACTUAL-360         VALUE "ACT/360".
0069:                88  WS-ACTUAL-365         VALUE "ACT/365".
0070:                88  WS-30-360             VALUE "30/360 ".
0071: 
0072:       *    ---- Formatted Date Output ----
0073:            05  WS-FORMATTED-DATE         PIC X(10).
0074:       *        MM/DD/YYYY format
0075:            05  WS-FORMATTED-DATE-LONG    PIC X(20).
0076:       *        Month DD, YYYY format
0077: 
0078:            05  WS-MONTH-NAMES.
0079:                10  FILLER PIC X(9) VALUE "January  ".
0080:                10  FILLER PIC X(9) VALUE "February ".
0081:                10  FILLER PIC X(9) VALUE "March    ".
0082:                10  FILLER PIC X(9) VALUE "April    ".
0083:                10  FILLER PIC X(9) VALUE "May      ".
0084:                10  FILLER PIC X(9) VALUE "June     ".
0085:                10  FILLER PIC X(9) VALUE "July     ".
0086:                10  FILLER PIC X(9) VALUE "August   ".
0087:                10  FILLER PIC X(9) VALUE "September".
0088:                10  FILLER PIC X(9) VALUE "October  ".
0089:                10  FILLER PIC X(9) VALUE "November ".
0090:                10  FILLER PIC X(9) VALUE "December ".
0091:            05  WS-MONTH-TABLE REDEFINES WS-MONTH-NAMES.
0092:                10  WS-MONTH-NAME         PIC X(9)
0093:                                           OCCURS 12 TIMES.
```

