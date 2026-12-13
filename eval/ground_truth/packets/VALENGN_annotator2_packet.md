# CodeVouch C6 Blind Second-Annotator Packet — `VALENGN`

## Purpose & Blindness Rules
- This packet is prepared for an **independent second human engineer** per Contract **C6**.
- Annotator 1's extracted rules, line spans, and notes are **intentionally excluded** so your labels remain independent.
- Do **not** use AI/LLM tools, synthetic identities, or copy another annotator's file.
- **Authoritative Source Rule:** Label only what **executable COBOL statements** do. Treat COBOL comments strictly as claims to verify against executable code (note any comment-vs-code contradictions).
- **Module Focus:** Pure callable validation subprogram (VACT, VDAT, VAMT, LUHN, FULL). Check LINKAGE definitions, WS initialization defaults, INSPECT/IF checks, and COPYBOOK error codes.

## Output Schema & Instructions
Fill out `VALENGN_annotator2_blank.json` (save under a new filename such as `eval/ground_truth/valengn_annotator2.json`) and supply your real name in `annotator` and each rule's `labeled_by` list (`["<Your Name>"]`). Leave `agreed: false` until reconciliation.

Required fields per rule:
- `rule_id`: Provisional ID such as `GT-VALENGN-A2-001` (reconciled later)
- `module`: `"VALENGN"`
- `statement`: Concise description of the executable business rule
- `lines`: Non-empty list of 1-based physical spans `[{"file": "<filename>", "start": <int>, "end": <int>}]`
- `category`: One of `rounding | daycount | validation | tiering | status | io`
- `labeled_by`: `["<Your Name>"]`
- `agreed`: `false`
- `notes`: Optional observations (e.g., comment-vs-code contradictions, WORKING-STORAGE defaults)

## Complete Numbered Source & Copybooks (1-Based Physical Lines)

### `VALENGN.cbl` (`1`–`447`)
```cobol
0001:       ******************************************************************
0002:       * VALENGN.cbl - Validation Engine
0003:       *
0004:       * A callable subprogram that validates account numbers,
0005:       * transaction data, and implements the Luhn algorithm
0006:       * (the same checksum used by every credit card number).
0007:       *
0008:       * COBOL LESSON: This demonstrates COBOL's modular
0009:       * programming features:
0010:       * - LINKAGE SECTION for parameter passing
0011:       * - CALL BY REFERENCE vs BY CONTENT
0012:       * - Nested programs
0013:       * - Reusable validation logic
0014:       *
0015:       * The Luhn algorithm was patented in 1960 by Hans Peter
0016:       * Luhn of IBM. It's still used today on every Visa,
0017:       * Mastercard, and Amex card you've ever used.
0018:       ******************************************************************
0019: 
0020:        IDENTIFICATION DIVISION.
0021:        PROGRAM-ID.    VALENGN.
0022:        AUTHOR.        COBOL-BANKING-MASTERCLASS.
0023:        DATE-WRITTEN.  2026-03-29.
0024: 
0025:        ENVIRONMENT DIVISION.
0026: 
0027:        CONFIGURATION SECTION.
0028:        REPOSITORY.
0029:            FUNCTION ALL INTRINSIC.
0030: 
0031:        DATA DIVISION.
0032: 
0033:        WORKING-STORAGE SECTION.
0034: 
0035:       *    ---- Luhn Algorithm Working Fields ----
0036:       *    COBOL LESSON: The Luhn algorithm doubles every other
0037:       *    digit from right to left, subtracts 9 if result > 9,
0038:       *    then sums all digits. Valid if sum mod 10 = 0.
0039:        01  WS-LUHN-WORK.
0040:            05  WS-LUHN-INPUT             PIC X(20).
0041:            05  WS-LUHN-LENGTH            PIC 9(2).
0042:            05  WS-LUHN-SUM               PIC 9(5).
0043:            05  WS-LUHN-DIGIT             PIC 9(1).
0044:            05  WS-LUHN-DOUBLED           PIC 9(2).
0045:            05  WS-LUHN-IDX               PIC 9(2).
0046:            05  WS-LUHN-POSITION          PIC 9(2).
0047:            05  WS-LUHN-DOUBLE-FLAG       PIC X(1).
0048:                88  WS-SHOULD-DOUBLE      VALUE "Y".
0049:                88  WS-NO-DOUBLE          VALUE "N".
0050:            05  WS-LUHN-REMAINDER         PIC 9(1).
0051:            05  WS-LUHN-CHECK-DIGIT       PIC 9(1).
0052: 
0053:       *    ---- Date Validation Working Fields ----
0054:        01  WS-DATE-VAL-WORK.
0055:            05  WS-DV-DATE                PIC 9(8).
0056:            05  WS-DV-DATE-R REDEFINES WS-DV-DATE.
0057:                10  WS-DV-YYYY            PIC 9(4).
0058:                10  WS-DV-MM              PIC 9(2).
0059:                10  WS-DV-DD              PIC 9(2).
0060:            05  WS-DV-LEAP-FLAG           PIC X(1).
0061:                88  WS-DV-IS-LEAP         VALUE "Y".
0062:                88  WS-DV-NOT-LEAP        VALUE "N".
0063:            05  WS-DV-MAX-DAYS            PIC 9(2).
0064:            05  WS-DV-DAYS-IN-MONTHS.
0065:                10  FILLER PIC 9(2) VALUE 31.
0066:                10  FILLER PIC 9(2) VALUE 28.
0067:                10  FILLER PIC 9(2) VALUE 31.
0068:                10  FILLER PIC 9(2) VALUE 30.
0069:                10  FILLER PIC 9(2) VALUE 31.
0070:                10  FILLER PIC 9(2) VALUE 30.
0071:                10  FILLER PIC 9(2) VALUE 31.
0072:                10  FILLER PIC 9(2) VALUE 31.
0073:                10  FILLER PIC 9(2) VALUE 30.
0074:                10  FILLER PIC 9(2) VALUE 31.
0075:                10  FILLER PIC 9(2) VALUE 30.
0076:                10  FILLER PIC 9(2) VALUE 31.
0077:            05  WS-DV-DAYS-TABLE REDEFINES WS-DV-DAYS-IN-MONTHS.
0078:                10  WS-DV-MONTH-DAYS      PIC 9(2)
0079:                                           OCCURS 12 TIMES.
0080: 
0081:       *    ---- String Validation Working Fields ----
0082:        01  WS-STRING-WORK.
0083:            05  WS-STR-TALLY              PIC 9(5).
0084:            05  WS-STR-IDX                PIC 9(5).
0085:            05  WS-STR-CHAR               PIC X(1).
0086: 
0087:       *    ---- Account Number Validation ----
0088:        01  WS-ACCT-VAL-WORK.
0089:            05  WS-AV-BANK-CODE           PIC X(4).
0090:            05  WS-AV-BRANCH-CODE         PIC X(4).
0091:            05  WS-AV-SEQUENCE            PIC X(7).
0092:            05  WS-AV-CHECK-DIGIT         PIC 9(1).
0093:            05  WS-AV-COMPUTED-CHECK      PIC 9(1).
0094: 
0095:       *    ---- Validation Result ----
0096:        01  WS-RESULT                     PIC X(1).
0097:        01  WS-ERROR-CODE                 PIC X(4).
0098:        01  WS-ERROR-DESC                 PIC X(80).
0099: 
0100:       *    ---- Error Codes ----
0101:        COPY ERRCODES.
0102: 
0103:       *    ---- Constants ----
0104:        01  WS-VALID-BANK-CODES.
0105:       *    COBOL LESSON: OCCURS with VALUE defines a
0106:       *    pre-populated table (array). Each entry is a
0107:       *    valid bank routing prefix.
0108:            05  FILLER PIC X(4) VALUE "BNKA".
0109:            05  FILLER PIC X(4) VALUE "BNKB".
0110:            05  FILLER PIC X(4) VALUE "BNKC".
0111:            05  FILLER PIC X(4) VALUE "CRDU".
0112:            05  FILLER PIC X(4) VALUE "SAVL".
0113:        01  WS-BANK-TABLE REDEFINES WS-VALID-BANK-CODES.
0114:            05  WS-BANK-CODE              PIC X(4) OCCURS 5 TIMES.
0115:        01  WS-BANK-IDX                   PIC 9(1).
0116:        01  WS-BANK-FOUND                 PIC X(1).
0117: 
0118:       *    ---- Linkage Section ----
0119:       *    COBOL LESSON: LINKAGE SECTION defines parameters
0120:       *    passed from the calling program via CALL. These
0121:       *    variables don't have their own storage - they map
0122:       *    to memory owned by the caller (BY REFERENCE) or
0123:       *    to a copy (BY CONTENT).
0124:        LINKAGE SECTION.
0125: 
0126:        01  LS-FUNCTION-CODE              PIC X(4).
0127:       *    VACT = Validate Account Number
0128:       *    VDAT = Validate Date
0129:       *    VAMT = Validate Amount
0130:       *    LUHN = Luhn Check Digit
0131:       *    FULL = Full Transaction Validation
0132: 
0133:        01  LS-INPUT-DATA                 PIC X(80).
0134:        01  LS-RESULT-CODE                PIC X(1).
0135:       *    Y = Valid, N = Invalid
0136:        01  LS-ERROR-CODE                 PIC X(4).
0137:        01  LS-ERROR-MESSAGE              PIC X(80).
0138: 
0139:        PROCEDURE DIVISION USING
0140:            LS-FUNCTION-CODE
0141:            LS-INPUT-DATA
0142:            LS-RESULT-CODE
0143:            LS-ERROR-CODE
0144:            LS-ERROR-MESSAGE.
0145: 
0146:       ******************************************************************
0147:       * MAIN DISPATCH
0148:       *
0149:       * COBOL LESSON: A callable subprogram uses PROCEDURE
0150:       * DIVISION USING to receive parameters. The USING list
0151:       * must match the CALL statement in the calling program
0152:       * in order, size, and type.
0153:       ******************************************************************
0154:        0000-MAIN-DISPATCH.
0155:            MOVE "Y" TO LS-RESULT-CODE
0156:            MOVE SPACES TO LS-ERROR-CODE
0157:            MOVE SPACES TO LS-ERROR-MESSAGE
0158: 
0159:            EVALUATE LS-FUNCTION-CODE
0160:                WHEN "VACT"
0161:                    PERFORM 1000-VALIDATE-ACCOUNT-NUMBER
0162:                WHEN "VDAT"
0163:                    PERFORM 2000-VALIDATE-DATE
0164:                WHEN "VAMT"
0165:                    PERFORM 3000-VALIDATE-AMOUNT
0166:                WHEN "LUHN"
0167:                    PERFORM 4000-LUHN-CHECK
0168:                WHEN "FULL"
0169:                    PERFORM 5000-FULL-VALIDATION
0170:                WHEN OTHER
0171:                    MOVE "N" TO LS-RESULT-CODE
0172:                    MOVE "9999" TO LS-ERROR-CODE
0173:                    MOVE "Unknown validation function"
0174:                        TO LS-ERROR-MESSAGE
0175:            END-EVALUATE
0176: 
0177:            GOBACK
0178:            .
0179: 
0180:       ******************************************************************
0181:       * VALIDATE ACCOUNT NUMBER
0182:       *
0183:       * Checks: bank code, branch code, numeric sequence,
0184:       * and Luhn check digit.
0185:       ******************************************************************
0186:        1000-VALIDATE-ACCOUNT-NUMBER.
0187:       *    Extract components
0188:            MOVE LS-INPUT-DATA(1:4)  TO WS-AV-BANK-CODE
0189:            MOVE LS-INPUT-DATA(5:4)  TO WS-AV-BRANCH-CODE
0190:            MOVE LS-INPUT-DATA(9:7)  TO WS-AV-SEQUENCE
0191:            MOVE LS-INPUT-DATA(16:1) TO WS-AV-CHECK-DIGIT
0192: 
0193:       *    Validate bank code against known codes
0194:            MOVE "N" TO WS-BANK-FOUND
0195:            PERFORM VARYING WS-BANK-IDX FROM 1 BY 1
0196:                UNTIL WS-BANK-IDX > 5
0197:                IF WS-AV-BANK-CODE = WS-BANK-CODE(WS-BANK-IDX)
0198:                    MOVE "Y" TO WS-BANK-FOUND
0199:                END-IF
0200:            END-PERFORM
0201: 
0202:            IF WS-BANK-FOUND = "N"
0203:                MOVE "N" TO LS-RESULT-CODE
0204:                MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
0205:                MOVE "Invalid bank code in account number"
0206:                    TO LS-ERROR-MESSAGE
0207:                EXIT PARAGRAPH
0208:            END-IF
0209: 
0210:       *    Validate branch code is alphanumeric
0211:       *    COBOL LESSON: INSPECT TALLYING counts occurrences
0212:       *    of specific characters. Here we count how many
0213:       *    characters are NOT alphanumeric.
0214:            MOVE ZEROS TO WS-STR-TALLY
0215:            INSPECT WS-AV-BRANCH-CODE
0216:                TALLYING WS-STR-TALLY FOR ALL SPACES
0217:            IF WS-STR-TALLY > 0
0218:                MOVE "N" TO LS-RESULT-CODE
0219:                MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
0220:                MOVE "Branch code contains spaces"
0221:                    TO LS-ERROR-MESSAGE
0222:                EXIT PARAGRAPH
0223:            END-IF
0224: 
0225:       *    Validate sequence is numeric
0226:            IF WS-AV-SEQUENCE IS NOT NUMERIC
0227:                MOVE "N" TO LS-RESULT-CODE
0228:                MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
0229:                MOVE "Account sequence must be numeric"
0230:                    TO LS-ERROR-MESSAGE
0231:                EXIT PARAGRAPH
0232:            END-IF
0233: 
0234:       *    Validate Luhn check digit
0235:            MOVE LS-INPUT-DATA(1:16) TO WS-LUHN-INPUT
0236:            PERFORM 4100-CALCULATE-LUHN
0237:            .
0238: 
0239:       ******************************************************************
0240:       * VALIDATE DATE (YYYYMMDD format)
0241:       *
0242:       * COBOL LESSON: Date validation is a classic COBOL exercise.
0243:       * You must handle leap years, varying month lengths, and
0244:       * reasonable date ranges. Y2K bugs came from storing only
0245:       * 2-digit years (PIC 99 instead of PIC 9999).
0246:       ******************************************************************
0247:        2000-VALIDATE-DATE.
0248:            MOVE LS-INPUT-DATA(1:8) TO WS-DV-DATE
0249: 
0250:       *    Check if numeric
0251:            IF WS-DV-DATE IS NOT NUMERIC
0252:                MOVE "N" TO LS-RESULT-CODE
0253:                MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
0254:                MOVE "Date must be numeric (YYYYMMDD)"
0255:                    TO LS-ERROR-MESSAGE
0256:                EXIT PARAGRAPH
0257:            END-IF
0258: 
0259:       *    Check year range (1900-2099)
0260:            IF WS-DV-YYYY < 1900 OR WS-DV-YYYY > 2099
0261:                MOVE "N" TO LS-RESULT-CODE
0262:                MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
0263:                MOVE "Year must be between 1900 and 2099"
0264:                    TO LS-ERROR-MESSAGE
0265:                EXIT PARAGRAPH
0266:            END-IF
0267: 
0268:       *    Check month range
0269:            IF WS-DV-MM < 01 OR WS-DV-MM > 12
0270:                MOVE "N" TO LS-RESULT-CODE
0271:                MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
0272:                MOVE "Month must be between 01 and 12"
0273:                    TO LS-ERROR-MESSAGE
0274:                EXIT PARAGRAPH
0275:            END-IF
0276: 
0277:       *    Determine leap year
0278:       *    COBOL LESSON: Leap year rules:
0279:       *    - Divisible by 4 = leap year
0280:       *    - EXCEPT divisible by 100 = not leap year
0281:       *    - EXCEPT divisible by 400 = leap year
0282:       *    These rules caused many Y2K bugs because programmers
0283:       *    only checked divisibility by 4.
0284:            SET WS-DV-NOT-LEAP TO TRUE
0285:            IF FUNCTION MOD(WS-DV-YYYY, 4) = 0
0286:                SET WS-DV-IS-LEAP TO TRUE
0287:                IF FUNCTION MOD(WS-DV-YYYY, 100) = 0
0288:                    SET WS-DV-NOT-LEAP TO TRUE
0289:                    IF FUNCTION MOD(WS-DV-YYYY, 400) = 0
0290:                        SET WS-DV-IS-LEAP TO TRUE
0291:                    END-IF
0292:                END-IF
0293:            END-IF
0294: 
0295:       *    Get max days for month
0296:            MOVE WS-DV-MONTH-DAYS(WS-DV-MM) TO WS-DV-MAX-DAYS
0297:            IF WS-DV-MM = 2 AND WS-DV-IS-LEAP
0298:                MOVE 29 TO WS-DV-MAX-DAYS
0299:            END-IF
0300: 
0301:       *    Check day range
0302:            IF WS-DV-DD < 01 OR WS-DV-DD > WS-DV-MAX-DAYS
0303:                MOVE "N" TO LS-RESULT-CODE
0304:                MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
0305:                STRING "Day must be between 01 and "
0306:                       WS-DV-MAX-DAYS
0307:                       " for month " WS-DV-MM
0308:                    DELIMITED BY SIZE
0309:                    INTO LS-ERROR-MESSAGE
0310:                EXIT PARAGRAPH
0311:            END-IF
0312:            .
0313: 
0314:       ******************************************************************
0315:       * VALIDATE AMOUNT
0316:       *
0317:       * Ensures amount is numeric, positive (or zero for
0318:       * reversals), and within system limits.
0319:       ******************************************************************
0320:        3000-VALIDATE-AMOUNT.
0321:       *    COBOL LESSON: FUNCTION NUMVAL converts a string
0322:       *    containing a formatted number to a numeric value.
0323:       *    It handles commas, signs, and decimal points.
0324:            IF LS-INPUT-DATA(1:15) IS NOT NUMERIC
0325:                MOVE "N" TO LS-RESULT-CODE
0326:                MOVE ERR-INVALID-AMOUNT TO LS-ERROR-CODE
0327:                MOVE "Amount must be numeric"
0328:                    TO LS-ERROR-MESSAGE
0329:                EXIT PARAGRAPH
0330:            END-IF
0331: 
0332:       *    Check system maximum (10 billion)
0333:            IF LS-INPUT-DATA(1:15) > "999999999999999"
0334:                MOVE "N" TO LS-RESULT-CODE
0335:                MOVE ERR-EXCEEDS-LIMIT TO LS-ERROR-CODE
0336:                MOVE "Amount exceeds system maximum"
0337:                    TO LS-ERROR-MESSAGE
0338:            END-IF
0339:            .
0340: 
0341:       ******************************************************************
0342:       * LUHN CHECK - The Credit Card Algorithm
0343:       *
0344:       * This is one of the most famous algorithms in banking.
0345:       * Every credit/debit card number passes this check.
0346:       *
0347:       * Algorithm:
0348:       * 1. Starting from rightmost digit, double every second digit
0349:       * 2. If doubling results in > 9, subtract 9
0350:       * 3. Sum all digits
0351:       * 4. If total mod 10 = 0, the number is valid
0352:       *
0353:       * Example: 4539 1488 0343 6467
0354:       *   Original:  4 5 3 9 1 4 8 8 0 3 4 3 6 4 6 7
0355:       *   Doubled:   8 5 6 9 2 4 7 8 0 3 8 3 3 4 3 7
0356:       *   Sum = 80, 80 mod 10 = 0 => VALID
0357:       ******************************************************************
0358:        4000-LUHN-CHECK.
0359:            MOVE LS-INPUT-DATA TO WS-LUHN-INPUT
0360: 
0361:       *    Find the length (strip trailing spaces)
0362:       *    COBOL LESSON: FUNCTION LENGTH returns the defined
0363:       *    length. We use INSPECT to find actual content length.
0364:            MOVE 20 TO WS-LUHN-LENGTH
0365:            PERFORM UNTIL WS-LUHN-LENGTH < 1
0366:                OR WS-LUHN-INPUT(WS-LUHN-LENGTH:1) NOT = SPACE
0367:                SUBTRACT 1 FROM WS-LUHN-LENGTH
0368:            END-PERFORM
0369: 
0370:            PERFORM 4100-CALCULATE-LUHN
0371:            .
0372: 
0373:        4100-CALCULATE-LUHN.
0374:            MOVE ZEROS TO WS-LUHN-SUM
0375:            SET WS-NO-DOUBLE TO TRUE
0376: 
0377:       *    Process from right to left
0378:       *    COBOL LESSON: PERFORM VARYING is COBOL's for loop.
0379:       *    Here we count DOWN from the rightmost digit.
0380:            PERFORM VARYING WS-LUHN-IDX
0381:                FROM WS-LUHN-LENGTH BY -1
0382:                UNTIL WS-LUHN-IDX < 1
0383: 
0384:       *        Get the digit at this position
0385:       *        COBOL LESSON: Reference modification - field(pos:len)
0386:       *        extracts a substring. 1-based indexing.
0387:                MOVE WS-LUHN-INPUT(WS-LUHN-IDX:1)
0388:                    TO WS-LUHN-DIGIT
0389: 
0390:       *        Skip non-numeric characters
0391:                IF WS-LUHN-DIGIT IS NUMERIC
0392:                    IF WS-SHOULD-DOUBLE
0393:       *                Double this digit
0394:                        MULTIPLY WS-LUHN-DIGIT BY 2
0395:                            GIVING WS-LUHN-DOUBLED
0396:       *                If result > 9, subtract 9
0397:       *                (equivalent to summing the two digits)
0398:                        IF WS-LUHN-DOUBLED > 9
0399:                            SUBTRACT 9 FROM WS-LUHN-DOUBLED
0400:                        END-IF
0401:                        ADD WS-LUHN-DOUBLED TO WS-LUHN-SUM
0402:                        SET WS-NO-DOUBLE TO TRUE
0403:                    ELSE
0404:                        ADD WS-LUHN-DIGIT TO WS-LUHN-SUM
0405:                        SET WS-SHOULD-DOUBLE TO TRUE
0406:                    END-IF
0407:                END-IF
0408:            END-PERFORM
0409: 
0410:       *    Check if sum is divisible by 10
0411:            COMPUTE WS-LUHN-REMAINDER =
0412:                FUNCTION MOD(WS-LUHN-SUM, 10)
0413: 
0414:            IF WS-LUHN-REMAINDER NOT = 0
0415:                MOVE "N" TO LS-RESULT-CODE
0416:                MOVE ERR-LUHN-CHECK-FAILED TO LS-ERROR-CODE
0417:                STRING "Luhn check failed (sum="
0418:                       WS-LUHN-SUM ", mod=" WS-LUHN-REMAINDER ")"
0419:                    DELIMITED BY SIZE
0420:                    INTO LS-ERROR-MESSAGE
0421:            END-IF
0422:            .
0423: 
0424:       ******************************************************************
0425:       * FULL TRANSACTION VALIDATION
0426:       *
0427:       * Demonstrates calling internal paragraphs as a
0428:       * validation pipeline - each check builds on the last.
0429:       ******************************************************************
0430:        5000-FULL-VALIDATION.
0431:       *    Step 1: Validate account number
0432:            MOVE "VACT" TO LS-FUNCTION-CODE
0433:            PERFORM 1000-VALIDATE-ACCOUNT-NUMBER
0434:            IF LS-RESULT-CODE = "N"
0435:                EXIT PARAGRAPH
0436:            END-IF
0437: 
0438:       *    Step 2: Validate date
0439:            MOVE LS-INPUT-DATA(21:8) TO LS-INPUT-DATA
0440:            PERFORM 2000-VALIDATE-DATE
0441:            IF LS-RESULT-CODE = "N"
0442:                EXIT PARAGRAPH
0443:            END-IF
0444: 
0445:            DISPLAY "  Full validation passed for "
0446:                    LS-INPUT-DATA(1:16)
0447:            .
```

### `ERRCODES.cpy` (`1`–`67`)
```cobol
0001:       ******************************************************************
0002:       * ERRCODES.cpy - System Error Codes
0003:       *
0004:       * Centralized error code definitions used across all programs.
0005:       * In real mainframe shops, error codes like these are often
0006:       * documented in multi-hundred-page reference manuals.
0007:       *
0008:       * COBOL LESSON: Centralizing error codes in a copybook
0009:       * ensures consistency. When a new error condition is added,
0010:       * every program picks it up on next compile.
0011:       ******************************************************************
0012: 
0013:        01  ERROR-CODE-TABLE.
0014:       *    ---- Success ----
0015:            05  ERR-SUCCESS                PIC X(4) VALUE "0000".
0016:            05  ERR-SUCCESS-WARN           PIC X(4) VALUE "0004".
0017: 
0018:       *    ---- Input Validation Errors (1xxx) ----
0019:            05  ERR-INVALID-ACCT-NUM       PIC X(4) VALUE "1001".
0020:            05  ERR-INVALID-ACCT-TYPE      PIC X(4) VALUE "1002".
0021:            05  ERR-INVALID-TXN-TYPE       PIC X(4) VALUE "1003".
0022:            05  ERR-INVALID-AMOUNT         PIC X(4) VALUE "1004".
0023:            05  ERR-INVALID-DATE           PIC X(4) VALUE "1005".
0024:            05  ERR-INVALID-CHECK-DIGIT    PIC X(4) VALUE "1006".
0025:            05  ERR-MISSING-REQUIRED       PIC X(4) VALUE "1007".
0026:            05  ERR-INVALID-STATUS         PIC X(4) VALUE "1008".
0027:            05  ERR-INVALID-CHANNEL        PIC X(4) VALUE "1009".
0028:            05  ERR-LUHN-CHECK-FAILED      PIC X(4) VALUE "1010".
0029: 
0030:       *    ---- Account Errors (2xxx) ----
0031:            05  ERR-ACCT-NOT-FOUND         PIC X(4) VALUE "2001".
0032:            05  ERR-ACCT-CLOSED            PIC X(4) VALUE "2002".
0033:            05  ERR-ACCT-FROZEN            PIC X(4) VALUE "2003".
0034:            05  ERR-ACCT-DORMANT           PIC X(4) VALUE "2004".
0035:            05  ERR-ACCT-EXISTS            PIC X(4) VALUE "2005".
0036:            05  ERR-ACCT-TYPE-MISMATCH     PIC X(4) VALUE "2006".
0037: 
0038:       *    ---- Transaction Errors (3xxx) ----
0039:            05  ERR-INSUFFICIENT-FUNDS     PIC X(4) VALUE "3001".
0040:            05  ERR-EXCEEDS-LIMIT          PIC X(4) VALUE "3002".
0041:            05  ERR-DUPLICATE-TXN          PIC X(4) VALUE "3003".
0042:            05  ERR-TXN-TOO-OLD            PIC X(4) VALUE "3004".
0043:            05  ERR-CONTRA-ACCT-INVALID    PIC X(4) VALUE "3005".
0044:            05  ERR-SAME-ACCOUNT           PIC X(4) VALUE "3006".
0045:            05  ERR-DAILY-LIMIT-EXCEEDED   PIC X(4) VALUE "3007".
0046:            05  ERR-HOLD-EXCEEDS-BALANCE   PIC X(4) VALUE "3008".
0047:            05  ERR-NEG-BALANCE-NOT-ALLOW  PIC X(4) VALUE "3009".
0048: 
0049:       *    ---- File/System Errors (9xxx) ----
0050:            05  ERR-FILE-OPEN-FAIL         PIC X(4) VALUE "9001".
0051:            05  ERR-FILE-READ-FAIL         PIC X(4) VALUE "9002".
0052:            05  ERR-FILE-WRITE-FAIL        PIC X(4) VALUE "9003".
0053:            05  ERR-FILE-NOT-FOUND         PIC X(4) VALUE "9004".
0054:            05  ERR-RECORD-LOCKED          PIC X(4) VALUE "9005".
0055:            05  ERR-SYSTEM-ERROR           PIC X(4) VALUE "9999".
0056: 
0057:       *    ---- Return Code Working Storage ----
0058:        01  WS-RETURN-CODE                 PIC X(4).
0059:            88  WS-RC-SUCCESS              VALUE "0000".
0060:            88  WS-RC-WARNING              VALUE "0004".
0061:            88  WS-RC-ERROR                VALUE "0008".
0062:            88  WS-RC-SEVERE               VALUE "0012".
0063:            88  WS-RC-FATAL                VALUE "0016".
0064: 
0065:        01  WS-ERROR-MESSAGE               PIC X(80).
0066:        01  WS-ERROR-PROGRAM              PIC X(8).
0067:        01  WS-ERROR-PARAGRAPH            PIC X(30).
```

