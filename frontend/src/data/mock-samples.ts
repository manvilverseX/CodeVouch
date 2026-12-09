/**
 * Local mock data for frontend Phase 1 demo state while the backend is offline.
 *
 * Clearly separated from real backend integration: replace these local demo
 * payloads with live API responses once `/openapi.json` and backend endpoints
 * are connected.
 */

export interface MockStageDefinition {
  step: number;
  title: string;
  shortLabel: string;
  description: string;
  mockDeliverable: string;
}

export interface MockCobolSample {
  id: 'VALENGN' | 'INTCALC';
  filename: string;
  subtitle: string;
  copybooks: string[];
  source: string;
}

export const EVIDENCE_STAGES: MockStageDefinition[] = [
  {
    step: 1,
    title: 'Understand',
    shortLabel: 'Business-Rule Extraction',
    description:
      'Extract candidate business rules from executable COBOL statements with 1-based source lines and risk flags.',
    mockDeliverable: 'Mock preview: extracted rule statements, PIC field risks, and comment claims.',
  },
  {
    step: 2,
    title: 'Validate & Lock In Behaviour',
    shortLabel: 'Characterization Tests',
    description:
      'Generate repair and held-out boundary fixtures and execute unmodified COBOL in the GnuCOBOL sandbox.',
    mockDeliverable: 'Mock preview: GnuCOBOL baseline outputs, coverage metrics, and held-out split.',
  },
  {
    step: 3,
    title: 'Translate & Compare',
    shortLabel: 'Java BigDecimal Parity',
    description:
      'Translate modules to Java BigDecimal, run side-by-side comparisons, and review each change unit with evidence.',
    mockDeliverable: 'Mock preview: per-change review queue and held-out parity comparison.',
  },
];

export const MOCK_COBOL_SAMPLES: Record<'VALENGN' | 'INTCALC', MockCobolSample> = {
  VALENGN: {
    id: 'VALENGN',
    filename: 'VALENGN.cbl',
    subtitle: 'Account number, date, amount & Luhn checksum validation engine',
    copybooks: ['ERRCODES.cpy'],
    source: `      ******************************************************************
      * VALENGN.cbl - Validation Engine (Local Mock Excerpt)
      * Mock demo content: replace with backend sample fetch when wired.
      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    VALENGN.
       AUTHOR.        COBOL-BANKING-MASTERCLASS.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-RESULT                     PIC X(1).
       01  WS-ERROR-CODE                 PIC X(4).
       01  WS-ERROR-DESC                 PIC X(80).
       COPY ERRCODES.

       01  WS-VALID-BANK-CODES.
           05  FILLER PIC X(4) VALUE "BNKA".
           05  FILLER PIC X(4) VALUE "BNKB".
           05  FILLER PIC X(4) VALUE "BNKC".
           05  FILLER PIC X(4) VALUE "CRDU".
           05  FILLER PIC X(4) VALUE "SAVL".
       01  WS-BANK-TABLE REDEFINES WS-VALID-BANK-CODES.
           05  WS-BANK-CODE              PIC X(4) OCCURS 5 TIMES.

       LINKAGE SECTION.
       01  LS-FUNCTION-CODE              PIC X(4).
       01  LS-INPUT-DATA                 PIC X(64).
       01  LS-RESULT-CODE                PIC X(1).
       01  LS-ERROR-CODE                 PIC X(4).
       01  LS-ERROR-MESSAGE              PIC X(80).

       PROCEDURE DIVISION USING
           LS-FUNCTION-CODE
           LS-INPUT-DATA
           LS-RESULT-CODE
           LS-ERROR-CODE
           LS-ERROR-MESSAGE.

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

           GOBACK.`,
  },
  INTCALC: {
    id: 'INTCALC',
    filename: 'INTCALC.cbl',
    subtitle: 'Compound interest calculator using ACT/360, ACT/365 & 30/360',
    copybooks: ['ACCTREC.cpy'],
    source: `      ******************************************************************
      * INTCALC.cbl - Interest Calculator (Local Mock Excerpt)
      * Mock demo content: replace with backend sample fetch when wired.
      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    INTCALC.
       AUTHOR.        COBOL-BANKING-MASTERCLASS.

       DATA DIVISION.
       FILE SECTION.
       FD  ACCOUNT-FILE.
       COPY ACCTREC.

       WORKING-STORAGE SECTION.
       01  WS-INTEREST-FIELDS.
           05  WS-PRINCIPAL              PIC S9(13)V99 COMP-3.
           05  WS-ANNUAL-RATE            PIC S9(3)V9(8) COMP-3.
           05  WS-DAYS-IN-YEAR           PIC S9(3) COMP-3.
           05  WS-INTEREST-AMOUNT        PIC S9(13)V99 COMP-3.
       01  WS-DAYCOUNT.
           05  WS-DC-CONVENTION          PIC X(7).
               88  WS-DC-ACT-360         VALUE "ACT/360".
               88  WS-DC-ACT-365         VALUE "ACT/365".
               88  WS-DC-30-360          VALUE "30/360 ".
           05  WS-DC-START-DATE          PIC 9(8).
           05  WS-DC-END-DATE            PIC 9(8).
           05  WS-DC-ACTUAL-DAYS         PIC S9(5) COMP-3.

       PROCEDURE DIVISION.
       0000-MAIN-CONTROL.
           PERFORM 2000-DEMONSTRATE-CONVENTIONS
           STOP RUN.

       2000-DEMONSTRATE-CONVENTIONS.
           MOVE 20260131 TO WS-DC-START-DATE
           MOVE 20260301 TO WS-DC-END-DATE

           SET WS-DC-ACT-360 TO TRUE
           PERFORM 2100-CALC-ACTUAL-DAYS
           MOVE 360 TO WS-DAYS-IN-YEAR
           COMPUTE WS-INTEREST-AMOUNT ROUNDED =
               100000.00 * 0.05 * WS-DC-ACTUAL-DAYS / 360
           DISPLAY "ACT/360 INTEREST=" WS-INTEREST-AMOUNT.`,
  },
};

/**
 * Sample C9 error envelope payload for HTTP 400 Invalid Input UI demonstration.
 */
export const MOCK_INVALID_INPUT_C9_ENVELOPE = {
  error: {
    code: 'INVALID_COBOL_INPUT',
    message:
      'Expected a non-empty .cbl COBOL source file with an IDENTIFICATION DIVISION or PROGRAM-ID header.',
    retryable: false,
    attempt: 1,
  },
};
