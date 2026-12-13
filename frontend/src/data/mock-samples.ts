/**
 * Bundled read-only COBOL sample definitions and 3-Stage Evidence Chain metadata.
 *
 * Line numbers in `VALENGN.cbl` and `INTCALC.cbl` match the pinned backend files in
 * `samples/cobol-banking-masterclass/` so Stage 1 rule line ranges align 1:1.
 */

export type SampleModuleId = 'VALENGN' | 'INTCALC';

export interface EvidenceStageDefinition {
  step: number;
  title: string;
  shortLabel: string;
  description: string;
}

export interface BundledCobolSample {
  id: SampleModuleId;
  filename: string;
  subtitle: string;
  copybooks: string[];
  source: string;
}

export interface BundledCopybookFile {
  filename: string;
  subtitle: string;
  source: string;
}

export const BUNDLED_COPYBOOK_FILES: Record<string, BundledCopybookFile> = {
  'ERRCODES.cpy': {
    filename: 'ERRCODES.cpy',
    subtitle: 'Centralized banking validation & system error codes',
    source: `      ******************************************************************
      * ERRCODES.cpy - System Error Codes
      *
      * Centralized error code definitions used across all programs.
      * In real mainframe shops, error codes like these are often
      * documented in multi-hundred-page reference manuals.
      *
      * COBOL LESSON: Centralizing error codes in a copybook
      * ensures consistency. When a new error condition is added,
      * every program picks it up on next compile.
      ******************************************************************

       01  ERROR-CODE-TABLE.
      *    ---- Success ----
           05  ERR-SUCCESS                PIC X(4) VALUE "0000".
           05  ERR-SUCCESS-WARN           PIC X(4) VALUE "0004".

      *    ---- Input Validation Errors (1xxx) ----
           05  ERR-INVALID-ACCT-NUM       PIC X(4) VALUE "1001".
           05  ERR-INVALID-ACCT-TYPE      PIC X(4) VALUE "1002".
           05  ERR-INVALID-TXN-TYPE       PIC X(4) VALUE "1003".
           05  ERR-INVALID-AMOUNT         PIC X(4) VALUE "1004".
           05  ERR-INVALID-DATE           PIC X(4) VALUE "1005".
           05  ERR-INVALID-CHECK-DIGIT    PIC X(4) VALUE "1006".
           05  ERR-MISSING-REQUIRED       PIC X(4) VALUE "1007".
           05  ERR-INVALID-STATUS         PIC X(4) VALUE "1008".
           05  ERR-INVALID-CHANNEL        PIC X(4) VALUE "1009".
           05  ERR-LUHN-CHECK-FAILED      PIC X(4) VALUE "1010".

      *    ---- Account Errors (2xxx) ----
           05  ERR-ACCT-NOT-FOUND         PIC X(4) VALUE "2001".
           05  ERR-ACCT-CLOSED            PIC X(4) VALUE "2002".
           05  ERR-ACCT-FROZEN            PIC X(4) VALUE "2003".
           05  ERR-ACCT-DORMANT           PIC X(4) VALUE "2004".
           05  ERR-ACCT-EXISTS            PIC X(4) VALUE "2005".
           05  ERR-ACCT-TYPE-MISMATCH     PIC X(4) VALUE "2006".

      *    ---- Transaction Errors (3xxx) ----
           05  ERR-INSUFFICIENT-FUNDS     PIC X(4) VALUE "3001".
           05  ERR-EXCEEDS-LIMIT          PIC X(4) VALUE "3002".
           05  ERR-DUPLICATE-TXN          PIC X(4) VALUE "3003".
           05  ERR-TXN-TOO-OLD            PIC X(4) VALUE "3004".
           05  ERR-CONTRA-ACCT-INVALID    PIC X(4) VALUE "3005".
           05  ERR-SAME-ACCOUNT           PIC X(4) VALUE "3006".
           05  ERR-DAILY-LIMIT-EXCEEDED   PIC X(4) VALUE "3007".
           05  ERR-HOLD-EXCEEDS-BALANCE   PIC X(4) VALUE "3008".
           05  ERR-NEG-BALANCE-NOT-ALLOW  PIC X(4) VALUE "3009".

      *    ---- File/System Errors (9xxx) ----
           05  ERR-FILE-OPEN-FAIL         PIC X(4) VALUE "9001".
           05  ERR-FILE-READ-FAIL         PIC X(4) VALUE "9002".
           05  ERR-FILE-WRITE-FAIL        PIC X(4) VALUE "9003".
           05  ERR-FILE-NOT-FOUND         PIC X(4) VALUE "9004".
           05  ERR-RECORD-LOCKED          PIC X(4) VALUE "9005".
           05  ERR-SYSTEM-ERROR           PIC X(4) VALUE "9999".

      *    ---- Return Code Working Storage ----
       01  WS-RETURN-CODE                 PIC X(4).
           88  WS-RC-SUCCESS              VALUE "0000".
           88  WS-RC-WARNING              VALUE "0004".
           88  WS-RC-ERROR                VALUE "0008".
           88  WS-RC-SEVERE               VALUE "0012".
           88  WS-RC-FATAL                VALUE "0016".

       01  WS-ERROR-MESSAGE               PIC X(80).
       01  WS-ERROR-PROGRAM              PIC X(8).
       01  WS-ERROR-PARAGRAPH            PIC X(30).`,
  },
  'ACCTREC.cpy': {
    filename: 'ACCTREC.cpy',
    subtitle: 'Account Master Record layout with COMP-3 packed decimal fields',
    source: `      ******************************************************************
      * ACCTREC.cpy - Account Master Record Layout
      *
      * This copybook defines the account master record used across
      * all programs. In real banking systems, copybooks like this
      * are maintained by a data administration team and shared
      * across hundreds of programs.
      *
      * COBOL LESSON: Copybooks are the original "shared types."
      * The COPY statement pulls this into any program that needs
      * it, ensuring consistent data layouts across the system.
      * REPLACE allows customizing prefixes per program.
      ******************************************************************

       01  ACCOUNT-MASTER-RECORD.
      *    ---- Account Identification ----
           05  ACCT-NUMBER                PIC X(16).
           05  ACCT-NUMBER-R REDEFINES ACCT-NUMBER.
      *        COBOL LESSON: REDEFINES lets you view the same
      *        memory differently. Here we break the account
      *        number into its components without extra storage.
               10  ACCT-BANK-CODE        PIC X(4).
               10  ACCT-BRANCH-CODE      PIC X(4).
               10  ACCT-SEQUENCE         PIC 9(7).
               10  ACCT-CHECK-DIGIT      PIC 9(1).

      *    ---- Account Classification ----
           05  ACCT-TYPE                  PIC X(2).
      *        COBOL LESSON: 88-level condition names make code
      *        read like English. Instead of IF ACCT-TYPE = "CH"
      *        you write IF ACCT-IS-CHECKING. Self-documenting.
               88  ACCT-IS-CHECKING       VALUE "CH".
               88  ACCT-IS-SAVINGS        VALUE "SV".
               88  ACCT-IS-MONEY-MARKET   VALUE "MM".
               88  ACCT-IS-CD             VALUE "CD".
               88  ACCT-IS-LOAN           VALUE "LN".
               88  ACCT-IS-MORTGAGE       VALUE "MG".
               88  ACCT-IS-CREDIT-CARD    VALUE "CC".
               88  ACCT-TYPE-VALID        VALUE "CH" "SV" "MM"
                                                "CD" "LN" "MG"
                                                "CC".
           05  ACCT-STATUS                PIC X(1).
               88  ACCT-ACTIVE            VALUE "A".
               88  ACCT-CLOSED            VALUE "C".
               88  ACCT-FROZEN            VALUE "F".
               88  ACCT-DORMANT           VALUE "D".
               88  ACCT-STATUS-VALID      VALUE "A" "C" "F" "D".

      *    ---- Customer Information ----
           05  ACCT-CUSTOMER-INFO.
               10  ACCT-CUST-ID           PIC X(12).
               10  ACCT-CUST-NAME.
                   15  ACCT-LAST-NAME     PIC X(30).
                   15  ACCT-FIRST-NAME    PIC X(20).
                   15  ACCT-MIDDLE-INIT   PIC X(1).
               10  ACCT-CUST-SSN          PIC X(11).
      *            SSN stored as XXX-XX-XXXX format
               10  ACCT-CUST-DOB          PIC 9(8).
      *            Date stored as YYYYMMDD - standard mainframe format
               10  ACCT-CUST-PHONE        PIC X(14).
               10  ACCT-CUST-EMAIL        PIC X(60).

      *    ---- Address Block ----
           05  ACCT-ADDRESS.
               10  ACCT-ADDR-LINE1        PIC X(40).
               10  ACCT-ADDR-LINE2        PIC X(40).
               10  ACCT-ADDR-CITY         PIC X(30).
               10  ACCT-ADDR-STATE        PIC X(2).
               10  ACCT-ADDR-ZIP          PIC X(10).

      *    ---- Financial Data ----
      *        COBOL LESSON: COMP-3 (packed decimal) stores two
      *        digits per byte plus a sign nibble. PIC S9(13)V99
      *        means: signed, 13 integer digits, 2 decimal places.
      *        This is EXACT arithmetic - no floating point errors.
      *        Banks NEVER use floating point for money.
           05  ACCT-FINANCIAL-DATA.
               10  ACCT-CURRENT-BAL       PIC S9(13)V99 COMP-3.
               10  ACCT-AVAILABLE-BAL      PIC S9(13)V99 COMP-3.
               10  ACCT-PENDING-BAL        PIC S9(13)V99 COMP-3.
               10  ACCT-HOLD-AMOUNT        PIC S9(13)V99 COMP-3.
               10  ACCT-CREDIT-LIMIT       PIC S9(13)V99 COMP-3.
               10  ACCT-INTEREST-RATE      PIC S9(3)V9(6) COMP-3.
               10  ACCT-ACCRUED-INT        PIC S9(13)V99 COMP-3.
               10  ACCT-YTD-INTEREST       PIC S9(13)V99 COMP-3.
               10  ACCT-YTD-FEES           PIC S9(11)V99 COMP-3.
               10  ACCT-OVERDRAFT-LIMIT    PIC S9(11)V99 COMP-3.
               10  ACCT-MIN-BALANCE        PIC S9(11)V99 COMP-3.

      *    ---- Date Tracking ----
           05  ACCT-DATES.
               10  ACCT-OPEN-DATE         PIC 9(8).
               10  ACCT-CLOSE-DATE        PIC 9(8).
               10  ACCT-LAST-TXN-DATE     PIC 9(8).
               10  ACCT-LAST-STMT-DATE    PIC 9(8).
               10  ACCT-MATURITY-DATE     PIC 9(8).
               10  ACCT-NEXT-REVIEW       PIC 9(8).

      *    ---- Activity Counters ----
      *        COBOL LESSON: COMP (pure binary) is used for
      *        counters and indices where exact decimal math
      *        isn't needed. It's faster for arithmetic.
           05  ACCT-ACTIVITY.
               10  ACCT-TXN-COUNT-MTD     PIC 9(7) COMP.
               10  ACCT-TXN-COUNT-YTD     PIC 9(9) COMP.
               10  ACCT-NSF-COUNT-YTD     PIC 9(3) COMP.
               10  ACCT-OD-COUNT-YTD      PIC 9(3) COMP.

      *    ---- Flags and Indicators ----
           05  ACCT-FLAGS.
               10  ACCT-STMT-FLAG         PIC X(1).
                   88  ACCT-STMT-PAPER    VALUE "P".
                   88  ACCT-STMT-ELECTRONIC VALUE "E".
                   88  ACCT-STMT-BOTH     VALUE "B".
               10  ACCT-OD-PROTECT-FLAG   PIC X(1).
                   88  ACCT-OD-PROTECTED  VALUE "Y".
               10  ACCT-ESCHEAT-FLAG      PIC X(1).
                   88  ACCT-ESCHEAT-RISK  VALUE "Y".
               10  ACCT-VIP-FLAG          PIC X(1).
                   88  ACCT-IS-VIP        VALUE "Y".
               10  ACCT-FILLER            PIC X(20).
      *            Reserved for future use - standard practice
      *            in mainframe systems to avoid file rebuilds`,
  },
  'DATEUTIL.cpy': {
    filename: 'DATEUTIL.cpy',
    subtitle: 'Date arithmetic, leap year flags & day-count working areas',
    source: `      ******************************************************************
      * DATEUTIL.cpy - Date Handling Utilities
      *
      * Date arithmetic in COBOL is notoriously tricky. Before
      * intrinsic functions were added, programmers wrote their
      * own leap year checks and Julian date converters. Y2K was
      * a massive effort precisely because of how dates were stored.
      *
      * COBOL LESSON: The FUNCTION keyword accesses intrinsic
      * functions added in COBOL-85 and expanded in COBOL-2002.
      * INTEGER-OF-DATE converts YYYYMMDD to a Julian day number
      * for easy date arithmetic.
      ******************************************************************

       01  WS-DATE-WORK-AREAS.
           05  WS-CURRENT-DATE-FULL.
               10  WS-CURRENT-YYYY       PIC 9(4).
               10  WS-CURRENT-MM         PIC 9(2).
               10  WS-CURRENT-DD         PIC 9(2).
           05  WS-CURRENT-DATE-INT REDEFINES
               WS-CURRENT-DATE-FULL      PIC 9(8).

           05  WS-CURRENT-TIME-FULL.
               10  WS-CURRENT-HH         PIC 9(2).
               10  WS-CURRENT-MI         PIC 9(2).
               10  WS-CURRENT-SS         PIC 9(2).
               10  WS-CURRENT-HS         PIC 9(2).

           05  WS-WORK-DATE-1            PIC 9(8).
           05  WS-WORK-DATE-2            PIC 9(8).
           05  WS-JULIAN-1               PIC 9(7).
           05  WS-JULIAN-2               PIC 9(7).
           05  WS-DAYS-BETWEEN           PIC S9(5) COMP-3.

      *    ---- Days in Month Table ----
      *    COBOL LESSON: OCCURS creates an array (table).
      *    This table holds the number of days in each month.
           05  WS-DAYS-IN-MONTHS.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 28.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
           05  WS-DAYS-TABLE REDEFINES WS-DAYS-IN-MONTHS.
               10  WS-DAYS-IN-MONTH      PIC 9(2)
                                          OCCURS 12 TIMES.

      *    ---- Leap Year Work Fields ----
           05  WS-LEAP-YEAR-FLAG         PIC X(1).
               88  WS-IS-LEAP-YEAR       VALUE "Y".
               88  WS-NOT-LEAP-YEAR      VALUE "N".
           05  WS-WORK-YEAR              PIC 9(4).
           05  WS-WORK-MONTH             PIC 9(2).
           05  WS-WORK-DAY               PIC 9(2).
           05  WS-YEAR-DAYS              PIC 9(3).

      *    ---- Day Count Convention ----
      *    Used in interest calculations - different conventions
      *    for different product types
           05  WS-DAY-COUNT-CONV         PIC X(7).
               88  WS-ACTUAL-360         VALUE "ACT/360".
               88  WS-ACTUAL-365         VALUE "ACT/365".
               88  WS-30-360             VALUE "30/360 ".

      *    ---- Formatted Date Output ----
           05  WS-FORMATTED-DATE         PIC X(10).
      *        MM/DD/YYYY format
           05  WS-FORMATTED-DATE-LONG    PIC X(20).
      *        Month DD, YYYY format

           05  WS-MONTH-NAMES.
               10  FILLER PIC X(9) VALUE "January  ".
               10  FILLER PIC X(9) VALUE "February ".
               10  FILLER PIC X(9) VALUE "March    ".
               10  FILLER PIC X(9) VALUE "April    ".
               10  FILLER PIC X(9) VALUE "May      ".
               10  FILLER PIC X(9) VALUE "June     ".
               10  FILLER PIC X(9) VALUE "July     ".
               10  FILLER PIC X(9) VALUE "August   ".
               10  FILLER PIC X(9) VALUE "September".
               10  FILLER PIC X(9) VALUE "October  ".
               10  FILLER PIC X(9) VALUE "November ".
               10  FILLER PIC X(9) VALUE "December ".
           05  WS-MONTH-TABLE REDEFINES WS-MONTH-NAMES.
               10  WS-MONTH-NAME         PIC X(9)
                                          OCCURS 12 TIMES.`,
  },
};

export function resolveBundledSource(
  filename: string,
): { filename: string; subtitle: string; source: string; isCopybook: boolean } | null {
  const base = filename.split(/[\\/]/).pop()?.trim() ?? '';
  const upper = base.toUpperCase();

  for (const sample of Object.values(BUNDLED_COBOL_SAMPLES)) {
    if (sample.filename.toUpperCase() === upper) {
      return {
        filename: sample.filename,
        subtitle: sample.subtitle,
        source: sample.source,
        isCopybook: false,
      };
    }
  }

  for (const copybook of Object.values(BUNDLED_COPYBOOK_FILES)) {
    if (copybook.filename.toUpperCase() === upper) {
      return {
        filename: copybook.filename,
        subtitle: copybook.subtitle,
        source: copybook.source,
        isCopybook: true,
      };
    }
  }

  return null;
}

export const EVIDENCE_STAGES: EvidenceStageDefinition[] = [
  {
    step: 1,
    title: 'Understand',
    shortLabel: 'Business-rule extraction',
    description:
      'Extract candidate business rules from executable COBOL statements with 1-based source lines, risk flags, and static verification.',
  },
  {
    step: 2,
    title: 'Validate',
    shortLabel: 'Characterization against COBOL',
    description:
      'Check what the extracted rules predict against what the unmodified COBOL does, with line coverage. This is separate from Java parity.',
  },
  {
    step: 3,
    title: 'Translate & Compare',
    shortLabel: 'Java, parity, and human review',
    description:
      'Inspect the generated Java, compare its output with COBOL, then accept, edit, or reject each change. Every decision is added to the audit chain.',
  },
];

export const BUNDLED_COBOL_SAMPLES: Record<SampleModuleId, BundledCobolSample> = {
  VALENGN: {
    id: 'VALENGN',
    filename: 'VALENGN.cbl',
    subtitle: 'Account number, date, amount & Luhn checksum validation engine',
    copybooks: ['ERRCODES.cpy'],
    source: `      ******************************************************************
      * VALENGN.cbl - Validation Engine
      *
      * A callable subprogram that validates account numbers,
      * transaction data, and implements the Luhn algorithm
      * (the same checksum used by every credit card number).
      *
      * COBOL LESSON: This demonstrates COBOL's modular
      * programming features:
      * - LINKAGE SECTION for parameter passing
      * - CALL BY REFERENCE vs BY CONTENT
      * - Nested programs
      * - Reusable validation logic
      *
      * The Luhn algorithm was patented in 1960 by Hans Peter
      * Luhn of IBM. It's still used today on every Visa,
      * Mastercard, and Amex card you've ever used.
      ******************************************************************

       IDENTIFICATION DIVISION.
       PROGRAM-ID.    VALENGN.
       AUTHOR.        COBOL-BANKING-MASTERCLASS.
       DATE-WRITTEN.  2026-03-29.

       ENVIRONMENT DIVISION.

       CONFIGURATION SECTION.
       REPOSITORY.
           FUNCTION ALL INTRINSIC.

       DATA DIVISION.

       WORKING-STORAGE SECTION.

      *    ---- Luhn Algorithm Working Fields ----
      *    COBOL LESSON: The Luhn algorithm doubles every other
      *    digit from right to left, subtracts 9 if result > 9,
      *    then sums all digits. Valid if sum mod 10 = 0.
       01  WS-LUHN-WORK.
           05  WS-LUHN-INPUT             PIC X(20).
           05  WS-LUHN-LENGTH            PIC 9(2).
           05  WS-LUHN-SUM               PIC 9(5).
           05  WS-LUHN-DIGIT             PIC 9(1).
           05  WS-LUHN-DOUBLED           PIC 9(2).
           05  WS-LUHN-IDX               PIC 9(2).
           05  WS-LUHN-POSITION          PIC 9(2).
           05  WS-LUHN-DOUBLE-FLAG       PIC X(1).
               88  WS-SHOULD-DOUBLE      VALUE "Y".
               88  WS-NO-DOUBLE          VALUE "N".
           05  WS-LUHN-REMAINDER         PIC 9(1).
           05  WS-LUHN-CHECK-DIGIT       PIC 9(1).

      *    ---- Date Validation Working Fields ----
       01  WS-DATE-VAL-WORK.
           05  WS-DV-DATE                PIC 9(8).
           05  WS-DV-DATE-R REDEFINES WS-DV-DATE.
               10  WS-DV-YYYY            PIC 9(4).
               10  WS-DV-MM              PIC 9(2).
               10  WS-DV-DD              PIC 9(2).
           05  WS-DV-LEAP-FLAG           PIC X(1).
               88  WS-DV-IS-LEAP         VALUE "Y".
               88  WS-DV-NOT-LEAP        VALUE "N".
           05  WS-DV-MAX-DAYS            PIC 9(2).
           05  WS-DV-DAYS-IN-MONTHS.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 28.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
               10  FILLER PIC 9(2) VALUE 30.
               10  FILLER PIC 9(2) VALUE 31.
           05  WS-DV-DAYS-TABLE REDEFINES WS-DV-DAYS-IN-MONTHS.
               10  WS-DV-MONTH-DAYS      PIC 9(2)
                                          OCCURS 12 TIMES.

      *    ---- String Validation Working Fields ----
       01  WS-STRING-WORK.
           05  WS-STR-TALLY              PIC 9(5).
           05  WS-STR-IDX                PIC 9(5).
           05  WS-STR-CHAR               PIC X(1).

      *    ---- Account Number Validation ----
       01  WS-ACCT-VAL-WORK.
           05  WS-AV-BANK-CODE           PIC X(4).
           05  WS-AV-BRANCH-CODE         PIC X(4).
           05  WS-AV-SEQUENCE            PIC X(7).
           05  WS-AV-CHECK-DIGIT         PIC 9(1).
           05  WS-AV-COMPUTED-CHECK      PIC 9(1).

      *    ---- Validation Result ----
       01  WS-RESULT                     PIC X(1).
       01  WS-ERROR-CODE                 PIC X(4).
       01  WS-ERROR-DESC                 PIC X(80).

      *    ---- Error Codes ----
       COPY ERRCODES.

      *    ---- Constants ----
       01  WS-VALID-BANK-CODES.
      *    COBOL LESSON: OCCURS with VALUE defines a
      *    pre-populated table (array). Each entry is a
      *    valid bank routing prefix.
           05  FILLER PIC X(4) VALUE "BNKA".
           05  FILLER PIC X(4) VALUE "BNKB".
           05  FILLER PIC X(4) VALUE "BNKC".
           05  FILLER PIC X(4) VALUE "CRDU".
           05  FILLER PIC X(4) VALUE "SAVL".
       01  WS-BANK-TABLE REDEFINES WS-VALID-BANK-CODES.
           05  WS-BANK-CODE              PIC X(4) OCCURS 5 TIMES.
       01  WS-BANK-IDX                   PIC 9(1).
       01  WS-BANK-FOUND                 PIC X(1).

      *    ---- Linkage Section ----
      *    COBOL LESSON: LINKAGE SECTION defines parameters
      *    passed from the calling program via CALL. These
      *    variables don't have their own storage - they map
      *    to memory owned by the caller (BY REFERENCE) or
      *    to a copy (BY CONTENT).
       LINKAGE SECTION.

       01  LS-FUNCTION-CODE              PIC X(4).
      *    VACT = Validate Account Number
      *    VDAT = Validate Date
      *    VAMT = Validate Amount
      *    LUHN = Luhn Check Digit
      *    FULL = Full Transaction Validation

       01  LS-INPUT-DATA                 PIC X(80).
       01  LS-RESULT-CODE                PIC X(1).
      *    Y = Valid, N = Invalid
       01  LS-ERROR-CODE                 PIC X(4).
       01  LS-ERROR-MESSAGE              PIC X(80).

       PROCEDURE DIVISION USING
           LS-FUNCTION-CODE
           LS-INPUT-DATA
           LS-RESULT-CODE
           LS-ERROR-CODE
           LS-ERROR-MESSAGE.

      ******************************************************************
      * MAIN DISPATCH
      *
      * COBOL LESSON: A callable subprogram uses PROCEDURE
      * DIVISION USING to receive parameters. The USING list
      * must match the CALL statement in the calling program
      * in order, size, and type.
      ******************************************************************
       0000-MAIN-DISPATCH.
           MOVE "Y" TO LS-RESULT-CODE
           MOVE SPACES TO LS-ERROR-CODE
           MOVE SPACES TO LS-ERROR-MESSAGE

           EVALUATE LS-FUNCTION-CODE
               WHEN "VACT"
                   PERFORM 1000-VALIDATE-ACCOUNT-NUMBER
               WHEN "VDAT"
                   PERFORM 2000-VALIDATE-DATE
               WHEN "VAMT"
                   PERFORM 3000-VALIDATE-AMOUNT
               WHEN "LUHN"
                   PERFORM 4000-LUHN-CHECK
               WHEN "FULL"
                   PERFORM 5000-FULL-VALIDATION
               WHEN OTHER
                   MOVE "N" TO LS-RESULT-CODE
                   MOVE "9999" TO LS-ERROR-CODE
                   MOVE "Unknown validation function"
                       TO LS-ERROR-MESSAGE
           END-EVALUATE

           GOBACK
           .

      ******************************************************************
      * VALIDATE ACCOUNT NUMBER
      *
      * Checks: bank code, branch code, numeric sequence,
      * and Luhn check digit.
      ******************************************************************
       1000-VALIDATE-ACCOUNT-NUMBER.
      *    Extract components
           MOVE LS-INPUT-DATA(1:4)  TO WS-AV-BANK-CODE
           MOVE LS-INPUT-DATA(5:4)  TO WS-AV-BRANCH-CODE
           MOVE LS-INPUT-DATA(9:7)  TO WS-AV-SEQUENCE
           MOVE LS-INPUT-DATA(16:1) TO WS-AV-CHECK-DIGIT

      *    Validate bank code against known codes
           MOVE "N" TO WS-BANK-FOUND
           PERFORM VARYING WS-BANK-IDX FROM 1 BY 1
               UNTIL WS-BANK-IDX > 5
               IF WS-AV-BANK-CODE = WS-BANK-CODE(WS-BANK-IDX)
                   MOVE "Y" TO WS-BANK-FOUND
               END-IF
           END-PERFORM

           IF WS-BANK-FOUND = "N"
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
               MOVE "Invalid bank code in account number"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Validate branch code is alphanumeric
      *    COBOL LESSON: INSPECT TALLYING counts occurrences
      *    of specific characters. Here we count how many
      *    characters are NOT alphanumeric.
           MOVE ZEROS TO WS-STR-TALLY
           INSPECT WS-AV-BRANCH-CODE
               TALLYING WS-STR-TALLY FOR ALL SPACES
           IF WS-STR-TALLY > 0
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
               MOVE "Branch code contains spaces"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Validate sequence is numeric
           IF WS-AV-SEQUENCE IS NOT NUMERIC
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-ACCT-NUM TO LS-ERROR-CODE
               MOVE "Account sequence must be numeric"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Validate Luhn check digit
           MOVE LS-INPUT-DATA(1:16) TO WS-LUHN-INPUT
           PERFORM 4100-CALCULATE-LUHN
           .

      ******************************************************************
      * VALIDATE DATE (YYYYMMDD format)
      *
      * COBOL LESSON: Date validation is a classic COBOL exercise.
      * You must handle leap years, varying month lengths, and
      * reasonable date ranges. Y2K bugs came from storing only
      * 2-digit years (PIC 99 instead of PIC 9999).
      ******************************************************************
       2000-VALIDATE-DATE.
           MOVE LS-INPUT-DATA(1:8) TO WS-DV-DATE

      *    Check if numeric
           IF WS-DV-DATE IS NOT NUMERIC
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
               MOVE "Date must be numeric (YYYYMMDD)"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Check year range (1900-2099)
           IF WS-DV-YYYY < 1900 OR WS-DV-YYYY > 2099
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
               MOVE "Year must be between 1900 and 2099"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Check month range
           IF WS-DV-MM < 01 OR WS-DV-MM > 12
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
               MOVE "Month must be between 01 and 12"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Determine leap year
      *    COBOL LESSON: Leap year rules:
      *    - Divisible by 4 = leap year
      *    - EXCEPT divisible by 100 = not leap year
      *    - EXCEPT divisible by 400 = leap year
      *    These rules caused many Y2K bugs because programmers
      *    only checked divisibility by 4.
           SET WS-DV-NOT-LEAP TO TRUE
           IF FUNCTION MOD(WS-DV-YYYY, 4) = 0
               SET WS-DV-IS-LEAP TO TRUE
               IF FUNCTION MOD(WS-DV-YYYY, 100) = 0
                   SET WS-DV-NOT-LEAP TO TRUE
                   IF FUNCTION MOD(WS-DV-YYYY, 400) = 0
                       SET WS-DV-IS-LEAP TO TRUE
                   END-IF
               END-IF
           END-IF

      *    Get max days for month
           MOVE WS-DV-MONTH-DAYS(WS-DV-MM) TO WS-DV-MAX-DAYS
           IF WS-DV-MM = 2 AND WS-DV-IS-LEAP
               MOVE 29 TO WS-DV-MAX-DAYS
           END-IF

      *    Check day range
           IF WS-DV-DD < 01 OR WS-DV-DD > WS-DV-MAX-DAYS
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-DATE TO LS-ERROR-CODE
               STRING "Day must be between 01 and "
                      WS-DV-MAX-DAYS
                      " for month " WS-DV-MM
                   DELIMITED BY SIZE
                   INTO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF
           .

      ******************************************************************
      * VALIDATE AMOUNT
      *
      * Ensures amount is numeric, positive (or zero for
      * reversals), and within system limits.
      ******************************************************************
       3000-VALIDATE-AMOUNT.
      *    COBOL LESSON: FUNCTION NUMVAL converts a string
      *    containing a formatted number to a numeric value.
      *    It handles commas, signs, and decimal points.
           IF LS-INPUT-DATA(1:15) IS NOT NUMERIC
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-INVALID-AMOUNT TO LS-ERROR-CODE
               MOVE "Amount must be numeric"
                   TO LS-ERROR-MESSAGE
               EXIT PARAGRAPH
           END-IF

      *    Check system maximum (10 billion)
           IF LS-INPUT-DATA(1:15) > "999999999999999"
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-EXCEEDS-LIMIT TO LS-ERROR-CODE
               MOVE "Amount exceeds system maximum"
                   TO LS-ERROR-MESSAGE
           END-IF
           .

      ******************************************************************
      * LUHN CHECK - The Credit Card Algorithm
      *
      * This is one of the most famous algorithms in banking.
      * Every credit/debit card number passes this check.
      *
      * Algorithm:
      * 1. Starting from rightmost digit, double every second digit
      * 2. If doubling results in > 9, subtract 9
      * 3. Sum all digits
      * 4. If total mod 10 = 0, the number is valid
      *
      * Example: 4539 1488 0343 6467
      *   Original:  4 5 3 9 1 4 8 8 0 3 4 3 6 4 6 7
      *   Doubled:   8 5 6 9 2 4 7 8 0 3 8 3 3 4 3 7
      *   Sum = 80, 80 mod 10 = 0 => VALID
      ******************************************************************
       4000-LUHN-CHECK.
           MOVE LS-INPUT-DATA TO WS-LUHN-INPUT

      *    Find the length (strip trailing spaces)
      *    COBOL LESSON: FUNCTION LENGTH returns the defined
      *    length. We use INSPECT to find actual content length.
           MOVE 20 TO WS-LUHN-LENGTH
           PERFORM UNTIL WS-LUHN-LENGTH < 1
               OR WS-LUHN-INPUT(WS-LUHN-LENGTH:1) NOT = SPACE
               SUBTRACT 1 FROM WS-LUHN-LENGTH
           END-PERFORM

           PERFORM 4100-CALCULATE-LUHN
           .

       4100-CALCULATE-LUHN.
           MOVE ZEROS TO WS-LUHN-SUM
           SET WS-NO-DOUBLE TO TRUE

      *    Process from right to left
      *    COBOL LESSON: PERFORM VARYING is COBOL's for loop.
      *    Here we count DOWN from the rightmost digit.
           PERFORM VARYING WS-LUHN-IDX
               FROM WS-LUHN-LENGTH BY -1
               UNTIL WS-LUHN-IDX < 1

      *        Get the digit at this position
      *        COBOL LESSON: Reference modification - field(pos:len)
      *        extracts a substring. 1-based indexing.
               MOVE WS-LUHN-INPUT(WS-LUHN-IDX:1)
                   TO WS-LUHN-DIGIT

      *        Skip non-numeric characters
               IF WS-LUHN-DIGIT IS NUMERIC
                   IF WS-SHOULD-DOUBLE
      *                Double this digit
                       MULTIPLY WS-LUHN-DIGIT BY 2
                           GIVING WS-LUHN-DOUBLED
      *                If result > 9, subtract 9
      *                (equivalent to summing the two digits)
                       IF WS-LUHN-DOUBLED > 9
                           SUBTRACT 9 FROM WS-LUHN-DOUBLED
                       END-IF
                       ADD WS-LUHN-DOUBLED TO WS-LUHN-SUM
                       SET WS-NO-DOUBLE TO TRUE
                   ELSE
                       ADD WS-LUHN-DIGIT TO WS-LUHN-SUM
                       SET WS-SHOULD-DOUBLE TO TRUE
                   END-IF
               END-IF
           END-PERFORM

      *    Check if sum is divisible by 10
           COMPUTE WS-LUHN-REMAINDER =
               FUNCTION MOD(WS-LUHN-SUM, 10)

           IF WS-LUHN-REMAINDER NOT = 0
               MOVE "N" TO LS-RESULT-CODE
               MOVE ERR-LUHN-CHECK-FAILED TO LS-ERROR-CODE
               STRING "Luhn check failed (sum="
                      WS-LUHN-SUM ", mod=" WS-LUHN-REMAINDER ")"
                   DELIMITED BY SIZE
                   INTO LS-ERROR-MESSAGE
           END-IF
           .

      ******************************************************************
      * FULL TRANSACTION VALIDATION
      *
      * Demonstrates calling internal paragraphs as a
      * validation pipeline - each check builds on the last.
      ******************************************************************
       5000-FULL-VALIDATION.
      *    Step 1: Validate account number
           MOVE "VACT" TO LS-FUNCTION-CODE
           PERFORM 1000-VALIDATE-ACCOUNT-NUMBER
           IF LS-RESULT-CODE = "N"
               EXIT PARAGRAPH
           END-IF

      *    Step 2: Validate date
           MOVE LS-INPUT-DATA(21:8) TO LS-INPUT-DATA
           PERFORM 2000-VALIDATE-DATE
           IF LS-RESULT-CODE = "N"
               EXIT PARAGRAPH
           END-IF

           DISPLAY "  Full validation passed for "
                   LS-INPUT-DATA(1:16)
           .`,
  },
  INTCALC: {
    id: 'INTCALC',
    filename: 'INTCALC.cbl',
    subtitle: 'Compound interest calculator using ACT/360, ACT/365 & 30/360',
    copybooks: ['ACCTREC.cpy', 'DATEUTIL.cpy'],
    source: `      ******************************************************************
      * INTCALC.cbl - Interest Calculator
      *
      * Calculates compound interest using real banking day-count
      * conventions. Banks don't just multiply by a rate - they
      * use specific conventions that determine how many "days"
      * are in a year and how interest accrues daily.
      *
      * Day-Count Conventions:
      *   ACT/360 - Actual days, 360-day year (most commercial loans)
      *   ACT/365 - Actual days, 365-day year (UK bonds, some CDs)
      *   30/360  - 30 days/month, 360/year (US corporate bonds)
      *
      * COBOL LESSON: This program demonstrates:
      * - COMPUTE for complex formulas
      * - Packed decimal (COMP-3) for exact financial math
      * - ROUNDED phrase for proper rounding
      * - OCCURS DEPENDING ON for variable-length tables
      * - Nested PERFORM loops
      * - Day-count conventions used in real banking
      ******************************************************************

       IDENTIFICATION DIVISION.
       PROGRAM-ID.    INTCALC.
       AUTHOR.        COBOL-BANKING-MASTERCLASS.
       DATE-WRITTEN.  2026-03-29.

       ENVIRONMENT DIVISION.

       CONFIGURATION SECTION.
       REPOSITORY.
           FUNCTION ALL INTRINSIC.

       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCOUNT-FILE
               ASSIGN TO "ACCTMAST.DAT"
               ORGANIZATION IS INDEXED
               ACCESS MODE IS DYNAMIC
               RECORD KEY IS ACCT-NUMBER
               FILE STATUS IS WS-ACCT-FILE-STATUS.

           SELECT INTEREST-REPORT
               ASSIGN TO "INTEREST.RPT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-RPT-FILE-STATUS.

       DATA DIVISION.

       FILE SECTION.

       FD  ACCOUNT-FILE.
       COPY ACCTREC.

       FD  INTEREST-REPORT.
       01  RPT-LINE                      PIC X(132).

       WORKING-STORAGE SECTION.

       01  WS-FILE-STATUSES.
           05  WS-ACCT-FILE-STATUS       PIC X(2).
               88  WS-ACCT-OK            VALUE "00".
               88  WS-ACCT-EOF           VALUE "10".
           05  WS-RPT-FILE-STATUS        PIC X(2).

      *    ---- Interest Calculation Fields ----
      *    COBOL LESSON: PIC S9(x)V9(y) COMP-3 is the gold
      *    standard for financial arithmetic. S = signed,
      *    V = implied decimal point, COMP-3 = packed decimal.
      *    NEVER use COMP-1/COMP-2 (floating point) for money.
       01  WS-INTEREST-FIELDS.
           05  WS-PRINCIPAL              PIC S9(13)V99 COMP-3.
           05  WS-ANNUAL-RATE            PIC S9(3)V9(8) COMP-3.
           05  WS-DAILY-RATE             PIC S9(1)V9(12) COMP-3.
           05  WS-PERIOD-RATE            PIC S9(3)V9(8) COMP-3.
           05  WS-DAYS-IN-PERIOD         PIC S9(5) COMP-3.
           05  WS-DAYS-IN-YEAR           PIC S9(3) COMP-3.
           05  WS-INTEREST-AMOUNT        PIC S9(13)V99 COMP-3.
           05  WS-ACCRUED-TOTAL          PIC S9(13)V99 COMP-3.
           05  WS-COMPOUND-FACTOR        PIC S9(3)V9(12) COMP-3.
           05  WS-DAILY-INTEREST         PIC S9(13)V9(6) COMP-3.
           05  WS-RUNNING-BALANCE        PIC S9(13)V99 COMP-3.

      *    ---- Day Count Convention Fields ----
       01  WS-DAYCOUNT.
           05  WS-DC-CONVENTION          PIC X(7).
               88  WS-DC-ACT-360        VALUE "ACT/360".
               88  WS-DC-ACT-365        VALUE "ACT/365".
               88  WS-DC-30-360         VALUE "30/360 ".
           05  WS-DC-START-DATE          PIC 9(8).
           05  WS-DC-START-R REDEFINES WS-DC-START-DATE.
               10  WS-DC-START-YYYY      PIC 9(4).
               10  WS-DC-START-MM        PIC 9(2).
               10  WS-DC-START-DD        PIC 9(2).
           05  WS-DC-END-DATE            PIC 9(8).
           05  WS-DC-END-R REDEFINES WS-DC-END-DATE.
               10  WS-DC-END-YYYY        PIC 9(4).
               10  WS-DC-END-MM          PIC 9(2).
               10  WS-DC-END-DD          PIC 9(2).
           05  WS-DC-ACTUAL-DAYS         PIC S9(5) COMP-3.
           05  WS-DC-30-360-DAYS         PIC S9(5) COMP-3.
           05  WS-DC-D1                  PIC 9(2).
           05  WS-DC-D2                  PIC 9(2).
           05  WS-DC-M1                  PIC 9(2).
           05  WS-DC-M2                  PIC 9(2).
           05  WS-DC-Y1                  PIC 9(4).
           05  WS-DC-Y2                  PIC 9(4).

      *    ---- Compound Interest Schedule ----
      *    COBOL LESSON: OCCURS DEPENDING ON creates a
      *    variable-length table. The actual number of
      *    entries is determined at runtime. This is
      *    COBOL's version of a dynamic array.
       01  WS-SCHEDULE-CONTROL.
           05  WS-NUM-PERIODS            PIC 9(3) VALUE ZEROS.
           05  WS-PERIOD-IDX             PIC 9(3).
           05  WS-MAX-PERIODS            PIC 9(3) VALUE 60.

       01  WS-INTEREST-SCHEDULE.
           05  WS-SCHEDULE-ENTRY OCCURS 1 TO 60 TIMES
               DEPENDING ON WS-NUM-PERIODS.
               10  WS-SCHED-PERIOD       PIC 9(3).
               10  WS-SCHED-START-BAL    PIC S9(13)V99 COMP-3.
               10  WS-SCHED-INTEREST     PIC S9(13)V99 COMP-3.
               10  WS-SCHED-END-BAL      PIC S9(13)V99 COMP-3.
               10  WS-SCHED-RATE         PIC S9(3)V9(8) COMP-3.
               10  WS-SCHED-DAYS         PIC 9(3).

      *    ---- Tier Rate Table ----
      *    COBOL LESSON: Tiered interest rates are common in
      *    banking. Savings accounts often pay higher rates on
      *    higher balances. This table defines the tiers.
       01  WS-TIER-TABLE.
           05  WS-NUM-TIERS              PIC 9(1) VALUE 4.
           05  WS-TIER-ENTRY.
               10  WS-TIER-1.
                   15  WS-TIER-MIN-1     PIC S9(13)V99 COMP-3
                                         VALUE 0.
                   15  WS-TIER-MAX-1     PIC S9(13)V99 COMP-3
                                         VALUE 9999.99.
                   15  WS-TIER-RATE-1    PIC S9(3)V9(6) COMP-3
                                         VALUE 0.000100.
               10  WS-TIER-2.
                   15  WS-TIER-MIN-2     PIC S9(13)V99 COMP-3
                                         VALUE 10000.00.
                   15  WS-TIER-MAX-2     PIC S9(13)V99 COMP-3
                                         VALUE 49999.99.
                   15  WS-TIER-RATE-2    PIC S9(3)V9(6) COMP-3
                                         VALUE 0.020000.
               10  WS-TIER-3.
                   15  WS-TIER-MIN-3     PIC S9(13)V99 COMP-3
                                         VALUE 50000.00.
                   15  WS-TIER-MAX-3     PIC S9(13)V99 COMP-3
                                         VALUE 249999.99.
                   15  WS-TIER-RATE-3    PIC S9(3)V9(6) COMP-3
                                         VALUE 0.035000.
               10  WS-TIER-4.
                   15  WS-TIER-MIN-4     PIC S9(13)V99 COMP-3
                                         VALUE 250000.00.
                   15  WS-TIER-MAX-4     PIC S9(13)V99 COMP-3
                                         VALUE 9999999999999.99.
                   15  WS-TIER-RATE-4    PIC S9(3)V9(6) COMP-3
                                         VALUE 0.048500.

      *    ---- Date Utilities ----
       COPY DATEUTIL.

      *    ---- Processing Counters ----
       01  WS-COUNTERS.
           05  WS-ACCTS-PROCESSED        PIC 9(7) VALUE ZEROS.
           05  WS-TOTAL-INT-ACCRUED      PIC S9(15)V99 COMP-3
                                         VALUE ZEROS.

      *    ---- Report Fields ----
       01  WS-RPT-HEADER-1.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(50) VALUE
               "INTEREST ACCRUAL REPORT".
           05  FILLER PIC X(81) VALUE SPACES.

       01  WS-RPT-HEADER-2.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(131) VALUE ALL "=".

       01  WS-RPT-COL-HDR.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(16) VALUE "ACCOUNT         ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(4)  VALUE "TYPE".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(20) VALUE "BALANCE             ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(10) VALUE "RATE      ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(7)  VALUE "CONV   ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(5)  VALUE "DAYS ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(20) VALUE "INTEREST ACCRUED    ".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(20) VALUE "NEW BALANCE         ".
           05  FILLER PIC X(21) VALUE SPACES.

       01  WS-RPT-DETAIL.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-ACCT PIC X(16).
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-TYPE PIC X(4).
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-BAL  PIC $$$,$$$,$$$,$$9.99-.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-RATE PIC Z9.999999.
           05  FILLER PIC X(1)  VALUE "%".
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-CONV PIC X(7).
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-DAYS PIC ZZ,ZZ9.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-INT  PIC $$$,$$$,$$$,$$9.99-.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  WS-RD-NEWBAL PIC $$$,$$$,$$$,$$9.99-.
           05  FILLER PIC X(1)  VALUE SPACES.

       01  WS-RPT-FOOTER.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(131) VALUE ALL "-".

       01  WS-RPT-TOTAL-LINE.
           05  FILLER PIC X(1)  VALUE SPACES.
           05  FILLER PIC X(25) VALUE "TOTAL INTEREST ACCRUED:  ".
           05  WS-RT-TOTAL PIC $$$,$$$,$$$,$$$,$$9.99-.
           05  FILLER PIC X(5)  VALUE SPACES.
           05  FILLER PIC X(20) VALUE "ACCOUNTS PROCESSED: ".
           05  WS-RT-COUNT PIC ZZ,ZZ9.
           05  FILLER PIC X(33) VALUE SPACES.

      *    ---- Display Fields ----
       01  WS-DISPLAY-AMT               PIC $$$,$$$,$$$,$$9.99-.
       01  WS-DISPLAY-RATE              PIC Z9.999999.
       01  WS-EOF-FLAG                  PIC X(1) VALUE "N".
           88  WS-END-OF-FILE           VALUE "Y".

       PROCEDURE DIVISION.

      ******************************************************************
      * MAIN CONTROL
      ******************************************************************
       0000-MAIN-CONTROL.
           PERFORM 1000-INITIALIZE
           PERFORM 2000-DEMONSTRATE-CONVENTIONS
           PERFORM 3000-PROCESS-ACCOUNTS
           PERFORM 9000-TERMINATE
           STOP RUN
           .

      ******************************************************************
      * INITIALIZATION
      ******************************************************************
       1000-INITIALIZE.
           DISPLAY "================================================"
           DISPLAY "  INTCALC - Interest Calculator"
           DISPLAY "  COBOL Banking Masterclass"
           DISPLAY "================================================"
           DISPLAY SPACES

           MOVE FUNCTION CURRENT-DATE(1:8)
               TO WS-CURRENT-DATE-INT

           DISPLAY "Calculation Date: "
                   WS-CURRENT-MM "/" WS-CURRENT-DD "/"
                   WS-CURRENT-YYYY
           DISPLAY SPACES
           .

      ******************************************************************
      * DEMONSTRATE DAY-COUNT CONVENTIONS
      *
      * Shows how the same date range produces different day counts
      * depending on the convention. This directly affects how much
      * interest you pay or earn.
      ******************************************************************
       2000-DEMONSTRATE-CONVENTIONS.
           DISPLAY "================================================"
           DISPLAY "  Day-Count Convention Demonstration"
           DISPLAY "================================================"
           DISPLAY SPACES
           DISPLAY "  Same dates, different conventions = different"
           DISPLAY "  interest amounts. This is real banking math."
           DISPLAY SPACES

      *    Example: Jan 31 to Mar 1 (crossing Feb)
           MOVE 20260131 TO WS-DC-START-DATE
           MOVE 20260301 TO WS-DC-END-DATE

           DISPLAY "  Period: 01/31/2026 to 03/01/2026"
           DISPLAY "  Principal: $100,000.00  Rate: 5.00%"
           DISPLAY SPACES

      *    ---- ACT/360 ----
           SET WS-DC-ACT-360 TO TRUE
           PERFORM 2100-CALC-ACTUAL-DAYS
           MOVE 360 TO WS-DAYS-IN-YEAR
           COMPUTE WS-INTEREST-AMOUNT ROUNDED =
               100000.00 * 0.05 * WS-DC-ACTUAL-DAYS / 360
           MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
           DISPLAY "  ACT/360: " WS-DC-ACTUAL-DAYS
                   " actual days / 360 = " WS-DISPLAY-AMT

      *    ---- ACT/365 ----
           SET WS-DC-ACT-365 TO TRUE
           PERFORM 2100-CALC-ACTUAL-DAYS
           MOVE 365 TO WS-DAYS-IN-YEAR
           COMPUTE WS-INTEREST-AMOUNT ROUNDED =
               100000.00 * 0.05 * WS-DC-ACTUAL-DAYS / 365
           MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
           DISPLAY "  ACT/365: " WS-DC-ACTUAL-DAYS
                   " actual days / 365 = " WS-DISPLAY-AMT

      *    ---- 30/360 ----
           SET WS-DC-30-360 TO TRUE
           PERFORM 2200-CALC-30-360-DAYS
           MOVE 360 TO WS-DAYS-IN-YEAR
           COMPUTE WS-INTEREST-AMOUNT ROUNDED =
               100000.00 * 0.05 * WS-DC-30-360-DAYS / 360
           MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
           DISPLAY "  30/360:  " WS-DC-30-360-DAYS
                   " calculated days / 360 = " WS-DISPLAY-AMT

           DISPLAY SPACES
           DISPLAY "  Notice how ACT/360 yields more interest than"
           DISPLAY "  ACT/365 - banks prefer it for loans (borrower"
           DISPLAY "  pays more). 30/360 smooths out month lengths."
           DISPLAY SPACES

      *    ---- Compound Interest Demo ----
           DISPLAY "================================================"
           DISPLAY "  Compound Interest Schedule (Monthly, 12 months)"
           DISPLAY "================================================"
           DISPLAY SPACES

           MOVE 100000.00 TO WS-PRINCIPAL
           MOVE 0.048500   TO WS-ANNUAL-RATE
           MOVE 12          TO WS-NUM-PERIODS
           MOVE WS-PRINCIPAL TO WS-RUNNING-BALANCE

           DISPLAY "  Principal: $100,000.00  Rate: 4.85% APY"
           DISPLAY "  Compounding: Monthly"
           DISPLAY SPACES
           DISPLAY "  Period  Start Balance     Interest     "
                   "  End Balance"
           DISPLAY "  ------  ----------------  -----------  "
                   "  ----------------"

      *    COBOL LESSON: COMPUTE can handle complex formulas.
      *    The ROUNDED phrase ensures proper banker's rounding
      *    (round half to even), which is different from
      *    standard rounding and prevents systematic bias.
           PERFORM VARYING WS-PERIOD-IDX FROM 1 BY 1
               UNTIL WS-PERIOD-IDX > WS-NUM-PERIODS

               MOVE WS-PERIOD-IDX TO WS-SCHED-PERIOD(WS-PERIOD-IDX)
               MOVE WS-RUNNING-BALANCE
                   TO WS-SCHED-START-BAL(WS-PERIOD-IDX)

      *        Monthly interest = balance * (annual rate / 12)
               COMPUTE WS-INTEREST-AMOUNT ROUNDED =
                   WS-RUNNING-BALANCE * (WS-ANNUAL-RATE / 12)
               MOVE WS-INTEREST-AMOUNT
                   TO WS-SCHED-INTEREST(WS-PERIOD-IDX)

      *        Add interest to running balance (compound)
               ADD WS-INTEREST-AMOUNT TO WS-RUNNING-BALANCE
               MOVE WS-RUNNING-BALANCE
                   TO WS-SCHED-END-BAL(WS-PERIOD-IDX)

               DISPLAY "  " WS-PERIOD-IDX "      "
                   WS-SCHED-START-BAL(WS-PERIOD-IDX) "    "
                   WS-SCHED-INTEREST(WS-PERIOD-IDX) "    "
                   WS-SCHED-END-BAL(WS-PERIOD-IDX)
           END-PERFORM

           COMPUTE WS-INTEREST-AMOUNT =
               WS-RUNNING-BALANCE - WS-PRINCIPAL
           MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
           DISPLAY SPACES
           DISPLAY "  Total Interest Earned: " WS-DISPLAY-AMT
           MOVE WS-RUNNING-BALANCE TO WS-DISPLAY-AMT
           DISPLAY "  Final Balance:        " WS-DISPLAY-AMT
           DISPLAY SPACES
           .

      ******************************************************************
      * CALCULATE ACTUAL DAYS BETWEEN TWO DATES
      *
      * COBOL LESSON: FUNCTION INTEGER-OF-DATE converts a
      * Gregorian date (YYYYMMDD) to a Julian day number.
      * Subtracting two Julian day numbers gives you the
      * actual days between them. Simple and elegant.
      ******************************************************************
       2100-CALC-ACTUAL-DAYS.
           COMPUTE WS-DC-ACTUAL-DAYS =
               FUNCTION INTEGER-OF-DATE(WS-DC-END-DATE) -
               FUNCTION INTEGER-OF-DATE(WS-DC-START-DATE)
           .

      ******************************************************************
      * CALCULATE 30/360 DAYS
      *
      * The 30/360 convention assumes every month has 30 days
      * and every year has 360 days. This creates a "standardized"
      * day count that simplifies interest calculations.
      *
      * US 30/360 rules:
      * - If D1 = 31, set D1 = 30
      * - If D1 = 30 and D2 = 31, set D2 = 30
      * - Days = (Y2-Y1)*360 + (M2-M1)*30 + (D2-D1)
      ******************************************************************
       2200-CALC-30-360-DAYS.
           MOVE WS-DC-START-DD   TO WS-DC-D1
           MOVE WS-DC-END-DD     TO WS-DC-D2
           MOVE WS-DC-START-MM   TO WS-DC-M1
           MOVE WS-DC-END-MM     TO WS-DC-M2
           MOVE WS-DC-START-YYYY TO WS-DC-Y1
           MOVE WS-DC-END-YYYY   TO WS-DC-Y2

      *    Apply 30/360 adjustment rules
           IF WS-DC-D1 = 31
               MOVE 30 TO WS-DC-D1
           END-IF
           IF WS-DC-D1 = 30 AND WS-DC-D2 = 31
               MOVE 30 TO WS-DC-D2
           END-IF

      *    Calculate days
           COMPUTE WS-DC-30-360-DAYS =
               (WS-DC-Y2 - WS-DC-Y1) * 360
             + (WS-DC-M2 - WS-DC-M1) * 30
             + (WS-DC-D2 - WS-DC-D1)
           .

      ******************************************************************
      * PROCESS ALL ACCOUNTS - Calculate interest for each
      ******************************************************************
       3000-PROCESS-ACCOUNTS.
           DISPLAY "================================================"
           DISPLAY "  Processing Interest for All Accounts"
           DISPLAY "================================================"
           DISPLAY SPACES

           OPEN I-O ACCOUNT-FILE
           IF WS-ACCT-FILE-STATUS NOT = "00"
               DISPLAY "Cannot open Account Master File"
               DISPLAY "Status: " WS-ACCT-FILE-STATUS
               EXIT PARAGRAPH
           END-IF

           OPEN OUTPUT INTEREST-REPORT
           WRITE RPT-LINE FROM WS-RPT-HEADER-1
           WRITE RPT-LINE FROM WS-RPT-HEADER-2
           WRITE RPT-LINE FROM WS-RPT-COL-HDR
           WRITE RPT-LINE FROM WS-RPT-HEADER-2

           MOVE "N" TO WS-EOF-FLAG
           MOVE LOW-VALUES TO ACCT-NUMBER
           START ACCOUNT-FILE KEY NOT < ACCT-NUMBER
               INVALID KEY
                   DISPLAY "No accounts in file"
                   CLOSE ACCOUNT-FILE
                   CLOSE INTEREST-REPORT
                   EXIT PARAGRAPH
           END-START

           PERFORM UNTIL WS-END-OF-FILE
               READ ACCOUNT-FILE NEXT
                   AT END
                       SET WS-END-OF-FILE TO TRUE
                   NOT AT END
                       PERFORM 3100-CALC-ACCOUNT-INTEREST
               END-READ
           END-PERFORM

      *    Write report totals
           WRITE RPT-LINE FROM WS-RPT-FOOTER
           MOVE WS-TOTAL-INT-ACCRUED TO WS-RT-TOTAL
           MOVE WS-ACCTS-PROCESSED   TO WS-RT-COUNT
           WRITE RPT-LINE FROM WS-RPT-TOTAL-LINE

           CLOSE ACCOUNT-FILE
           CLOSE INTEREST-REPORT

           DISPLAY SPACES
           DISPLAY "Interest processing complete."
           DISPLAY "Accounts processed: " WS-ACCTS-PROCESSED
           MOVE WS-TOTAL-INT-ACCRUED TO WS-DISPLAY-AMT
           DISPLAY "Total interest:     " WS-DISPLAY-AMT
           DISPLAY SPACES
           .

      ******************************************************************
      * CALCULATE INTEREST FOR ONE ACCOUNT
      *
      * Determines the appropriate day-count convention based on
      * account type and calculates accrued interest.
      ******************************************************************
       3100-CALC-ACCOUNT-INTEREST.
      *    Skip accounts that don't earn interest
           IF ACCT-INTEREST-RATE = ZEROS
               EXIT PARAGRAPH
           END-IF

      *    Skip closed accounts
           IF ACCT-CLOSED
               EXIT PARAGRAPH
           END-IF

           ADD 1 TO WS-ACCTS-PROCESSED

      *    Determine day-count convention by account type
      *    COBOL LESSON: Different product types use different
      *    conventions. This is real banking practice.
           EVALUATE TRUE
               WHEN ACCT-IS-CHECKING
               WHEN ACCT-IS-SAVINGS
                   SET WS-DC-ACT-365 TO TRUE
                   MOVE "ACT/365" TO WS-DC-CONVENTION
               WHEN ACCT-IS-MONEY-MARKET
               WHEN ACCT-IS-CD
                   SET WS-DC-ACT-360 TO TRUE
                   MOVE "ACT/360" TO WS-DC-CONVENTION
               WHEN ACCT-IS-LOAN
               WHEN ACCT-IS-MORTGAGE
                   SET WS-DC-30-360 TO TRUE
                   MOVE "30/360 " TO WS-DC-CONVENTION
               WHEN OTHER
                   SET WS-DC-ACT-365 TO TRUE
                   MOVE "ACT/365" TO WS-DC-CONVENTION
           END-EVALUATE

      *    Calculate days since last statement
           IF ACCT-LAST-STMT-DATE > ZEROS
               MOVE ACCT-LAST-STMT-DATE TO WS-DC-START-DATE
           ELSE
               MOVE ACCT-OPEN-DATE TO WS-DC-START-DATE
           END-IF
           MOVE WS-CURRENT-DATE-INT TO WS-DC-END-DATE

      *    Get day count based on convention
           EVALUATE TRUE
               WHEN WS-DC-ACT-360
               WHEN WS-DC-ACT-365
                   PERFORM 2100-CALC-ACTUAL-DAYS
                   MOVE WS-DC-ACTUAL-DAYS TO WS-DAYS-IN-PERIOD
               WHEN WS-DC-30-360
                   PERFORM 2200-CALC-30-360-DAYS
                   MOVE WS-DC-30-360-DAYS TO WS-DAYS-IN-PERIOD
           END-EVALUATE

      *    Set year basis
           IF WS-DC-ACT-365
               MOVE 365 TO WS-DAYS-IN-YEAR
           ELSE
               MOVE 360 TO WS-DAYS-IN-YEAR
           END-IF

      *    Calculate daily interest accrual
      *    Interest = Principal * Rate * Days / Year Basis
           MOVE ACCT-INTEREST-RATE TO WS-ANNUAL-RATE
           MOVE ACCT-CURRENT-BAL   TO WS-PRINCIPAL

           IF WS-PRINCIPAL > ZEROS AND WS-DAYS-IN-PERIOD > ZEROS
               COMPUTE WS-INTEREST-AMOUNT ROUNDED =
                   WS-PRINCIPAL
                   * WS-ANNUAL-RATE
                   * WS-DAYS-IN-PERIOD
                   / WS-DAYS-IN-YEAR
           ELSE
               MOVE ZEROS TO WS-INTEREST-AMOUNT
           END-IF

      *    Update account accrued interest
           ADD WS-INTEREST-AMOUNT TO ACCT-ACCRUED-INT
           ADD WS-INTEREST-AMOUNT TO WS-TOTAL-INT-ACCRUED

      *    Write report detail
           MOVE SPACES TO WS-RPT-DETAIL
           MOVE ACCT-NUMBER        TO WS-RD-ACCT
           MOVE ACCT-TYPE          TO WS-RD-TYPE
           MOVE ACCT-CURRENT-BAL   TO WS-RD-BAL
           COMPUTE WS-RD-RATE = WS-ANNUAL-RATE * 100
           MOVE WS-DC-CONVENTION   TO WS-RD-CONV
           MOVE WS-DAYS-IN-PERIOD  TO WS-RD-DAYS
           MOVE WS-INTEREST-AMOUNT TO WS-RD-INT
           COMPUTE WS-RD-NEWBAL =
               ACCT-CURRENT-BAL + WS-INTEREST-AMOUNT
           WRITE RPT-LINE FROM WS-RPT-DETAIL

      *    Display to console
           MOVE WS-INTEREST-AMOUNT TO WS-DISPLAY-AMT
           DISPLAY "  " ACCT-NUMBER " "
                   ACCT-TYPE " "
                   WS-DC-CONVENTION " "
                   WS-DAYS-IN-PERIOD " days "
                   WS-DISPLAY-AMT
           .

      ******************************************************************
      * TERMINATION
      ******************************************************************
       9000-TERMINATE.
           DISPLAY "================================================"
           DISPLAY "  INTCALC Processing Complete"
           DISPLAY "================================================"
           DISPLAY SPACES
           .`,
  },
};
