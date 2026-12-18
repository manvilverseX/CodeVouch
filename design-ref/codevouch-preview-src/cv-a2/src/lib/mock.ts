import type {
  ArmResult,
  ChangeUnit,
  CodeLine,
  LedgerEvent,
  ParityResult,
  Rule,
  ThreadLink,
} from './types';

/* All data in this file is illustrative mock data for the UI preview.
   COBOL lines are quoted verbatim from samples/cobol-banking-masterclass/INTCALC.cbl
   (MIT, brookejlacey/cobol-banking-masterclass) with their real 1-based line numbers. */

export const RUN_ID = '7f3c9a1e-5b2d-4e8a-9c61-d04b2e8f11a7';
export const AS_OF = '20261212';

const raw = (start: number, src: string): CodeLine[] =>
  src.split('\n').map((text, i) => ({
    n: start + i,
    text,
    kind: text.trim() === '' ? 'blank' : /^\s{6}\*/.test(text) ? 'comment' : 'code',
  }));

export const COBOL_SCHEDULE = raw(
  354,
  `      *    COBOL LESSON: COMPUTE can handle complex formulas.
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
               ADD WS-INTEREST-AMOUNT TO WS-RUNNING-BALANCE`,
);

export const COBOL_ACCRUAL = raw(
  565,
  `      *    Calculate daily interest accrual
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
           ADD WS-INTEREST-AMOUNT TO WS-TOTAL-INT-ACCRUED`,
);

export const JAVA_ACCRUAL = raw(
  141,
  `    // R-INTCALC-007 · INTCALC.cbl:565-582
    BigDecimal annualRate = acct.interestRate();
    BigDecimal principal  = acct.currentBal();

    BigDecimal interest;
    if (principal.signum() > 0 && daysInPeriod > 0) {
        interest = principal
            .multiply(annualRate)
            .multiply(BigDecimal.valueOf(daysInPeriod))
            .divide(BigDecimal.valueOf(daysInYear),
                    2, RoundingMode.HALF_EVEN);
    } else {
        interest = BigDecimal.ZERO.setScale(2);
    }

    // Update account accrued interest
    acct.addAccruedInt(interest);
    totalIntAccrued = totalIntAccrued.add(interest);`,
);

export const JAVA_ACCRUAL_REPAIRED = JAVA_ACCRUAL.map((l) =>
  l.text.includes('HALF_EVEN') ? { ...l, text: l.text.replace('HALF_EVEN', 'HALF_UP') } : l,
);

export const ACCRUAL_THREADS: ThreadLink[] = [
  { cobol: 567, java: 142, status: 'match' },
  { cobol: 568, java: 143, status: 'match' },
  { cobol: 570, java: 146, status: 'match' },
  { cobol: 571, java: 150, status: 'mismatch' },
  { cobol: 572, java: 147, status: 'match' },
  { cobol: 573, java: 148, status: 'match' },
  { cobol: 574, java: 149, status: 'match' },
  { cobol: 577, java: 153, status: 'match' },
  { cobol: 581, java: 157, status: 'match' },
  { cobol: 582, java: 158, status: 'match' },
];

export const RULES: Rule[] = [
  {
    id: 'R-INTCALC-001',
    statement: 'End date of every accrual period is the system clock date (FUNCTION CURRENT-DATE), not an input field.',
    lines: { file: 'INTCALC.cbl', start: 266, end: 267 },
    category: 'daycount',
    risk: ['clock'],
    confidence: 0.97,
  },
  {
    id: 'R-INTCALC-004',
    statement: 'Year basis is 365 when convention is ACT/365, otherwise 360 (ACT/360 and 30/360 share it).',
    lines: { file: 'INTCALC.cbl', start: 559, end: 563 },
    category: 'daycount',
    risk: ['daycount'],
    confidence: 0.93,
  },
  {
    id: 'R-INTCALC-006',
    statement: 'Monthly schedule interest = running balance × (annual rate / 12), ROUNDED to 2 places each period.',
    lines: { file: 'INTCALC.cbl', start: 366, end: 367 },
    category: 'rounding',
    risk: ['rounding', 'comment-contradiction'],
    confidence: 0.88,
  },
  {
    id: 'R-INTCALC-007',
    statement: 'Daily accrual = principal × rate × days / year basis, ROUNDED; zero when principal or days ≤ 0.',
    lines: { file: 'INTCALC.cbl', start: 570, end: 578 },
    category: 'rounding',
    risk: ['rounding'],
    confidence: 0.91,
  },
  {
    id: 'R-INTCALC-009',
    statement: 'ACCT-CURRENT-BAL is a signed packed decimal S9(13)V99 COMP-3; negative balances accrue nothing.',
    lines: { file: 'ACCTREC.cpy', start: 78, end: 78 },
    category: 'validation',
    risk: ['comp-3'],
    confidence: 0.95,
  },
  {
    id: 'R-INTCALC-011',
    statement: 'Accrued interest is added to both the account and the run total before the report line is written.',
    lines: { file: 'INTCALC.cbl', start: 581, end: 582 },
    category: 'io',
    risk: [],
    confidence: 0.9,
  },
];

export const CONTRADICTION = {
  file: 'INTCALC.cbl',
  commentLines: [355, 357],
  codeLine: 366,
  claim: "banker's rounding (round half to even)",
  observed: 'half away from zero (.xx5 → up)',
  probe: { input: '12,450.0050', comment: '12,450.00', cobol: '12,450.01' },
};

export const PARITY: ParityResult = {
  case_id: 'INTCALC-0047',
  channel: 'INTEREST.RPT',
  verdict: 'mismatch',
  diffs: [
    {
      record: 47,
      field: 'INT-AMT',
      pic: 'S9(13)V99',
      legacy: '10.49',
      candidate: '10.48',
      kind: 'rounding',
      legacy_source: { file: 'INTCALC.cbl', line: 571 },
    },
    {
      record: 112,
      field: 'INT-AMT',
      pic: 'S9(13)V99',
      legacy: '1,204.65',
      candidate: '1,204.64',
      kind: 'rounding',
      legacy_source: { file: 'INTCALC.cbl', line: 571 },
    },
    {
      record: 203,
      field: 'DAYS-IN-PERIOD',
      pic: '9(5)',
      legacy: '29',
      candidate: '28',
      kind: 'date',
      legacy_source: { file: 'INTCALC.cbl', line: 545 },
    },
  ],
};

export const CHANGES: ChangeUnit[] = [
  {
    id: 'C-7f3c-003',
    title: 'Daily interest accrual',
    paragraph: '3100-CALC-ACCOUNT-INTEREST',
    cobol: { file: 'INTCALC.cbl', line: 565, end: 582 },
    java: { file: 'IntcalcTranslation.java', start: 141, end: 158 },
    state: 'checked',
    risk: ['rounding'],
    evidence: [
      { label: 'Repair set parity', value: '64 / 64', tone: 'ok' },
      { label: 'Held-out parity', value: '23 / 24', tone: 'warn' },
      { label: 'Repair attempts', value: '2 of 3', tone: 'warn' },
      { label: 'Trace lines hit', value: '565–582 · 14/14', tone: 'ok' },
    ],
    javaSnippet: JAVA_ACCRUAL_REPAIRED.map((l) => l.text).join('\n'),
    note: 'Attempt 1 used HALF_EVEN (followed the comment). Repaired to HALF_UP after record 47 diverged.',
  },
  {
    id: 'C-7f3c-001',
    title: 'Pin the hidden system clock',
    paragraph: '1000-INITIALIZE',
    cobol: { file: 'INTCALC.cbl', line: 266, end: 267 },
    java: { file: 'IntcalcTranslation.java', start: 38, end: 41 },
    state: 'checked',
    risk: ['clock'],
    evidence: [
      { label: 'AS_OF_DATE pinned', value: '20261212', tone: 'ok' },
      { label: 'Held-out parity', value: '24 / 24', tone: 'ok' },
      { label: 'Trace lines hit', value: '266–267 · 2/2', tone: 'ok' },
    ],
    javaSnippet: `    // R-INTCALC-001 · INTCALC.cbl:266-267
    LocalDate currentDate = LocalDate.now(clock);
    int wsCurrentDateInt = Integer.parseInt(
        currentDate.format(DateTimeFormatter.BASIC_ISO_DATE));`,
    note: 'Clock comes from case.json as_of_date through java.time.Clock.',
  },
  {
    id: 'C-7f3c-002',
    title: 'Year-basis selection',
    paragraph: '3100-CALC-ACCOUNT-INTEREST',
    cobol: { file: 'INTCALC.cbl', line: 559, end: 563 },
    java: { file: 'IntcalcTranslation.java', start: 129, end: 131 },
    state: 'checked',
    risk: ['daycount'],
    evidence: [
      { label: 'Held-out parity', value: '24 / 24', tone: 'ok' },
      { label: 'Mutants killed', value: '4 / 4', tone: 'ok' },
      { label: 'Trace lines hit', value: '559–563 · 4/5', tone: 'warn' },
    ],
    javaSnippet: `    // R-INTCALC-004 · INTCALC.cbl:559-563
    int daysInYear = (convention == DayCount.ACT_365)
        ? 365
        : 360;`,
    note: 'Line 561 (ELSE) was not reached by any held-out case using ACT/365 — boundary generator added 2 cases.',
  },
  {
    id: 'C-7f3c-004',
    title: 'Monthly compounding schedule',
    paragraph: '2000-DEMONSTRATE-CONVENTIONS',
    cobol: { file: 'INTCALC.cbl', line: 358, end: 372 },
    java: { file: 'IntcalcTranslation.java', start: 88, end: 101 },
    state: 'proposed',
    risk: ['rounding', 'comment-contradiction'],
    evidence: [
      { label: 'Held-out parity', value: 'pending', tone: 'warn' },
      { label: 'Comment vs code', value: 'contradiction', tone: 'bad' },
    ],
    javaSnippet: `    // R-INTCALC-006 · INTCALC.cbl:366-367
    for (int period = 1; period <= numPeriods; period++) {
        BigDecimal interest = runningBalance
            .multiply(annualRate.divide(TWELVE, MC))
            .setScale(2, RoundingMode.HALF_UP);
        runningBalance = runningBalance.add(interest);
    }`,
    note: 'Comment at 355–357 claims half-even. Stage 2 observed half-up. Translation follows the code.',
  },
];

export const ARMS: ArmResult[] = [
  {
    arm: 'B0',
    label: 'One-shot prompt',
    blurb: 'Source + copybooks, single call',
    parity: 0.71,
    runs: { ok: 3, failed: 2 },
    wallMin: 1.4,
    tokensK: 38,
    costInr: 4.1,
  },
  {
    arm: 'B1',
    label: 'Compiler feedback',
    blurb: 'Same retry budget, compiler errors only',
    parity: 0.79,
    runs: { ok: 4, failed: 1 },
    wallMin: 3.9,
    tokensK: 112,
    costInr: 11.8,
  },
  {
    arm: 'B2',
    label: 'CodeVouch',
    blurb: 'Rules → characterization tests → bounded repair',
    parity: 0.96,
    runs: { ok: 5, failed: 0 },
    wallMin: 9.6,
    tokensK: 246,
    costInr: 26.3,
  },
];

/* Deterministic pseudo-hash for the preview ledger (real ledger: sha256, C8). */
export function fakeHash(seed: string): string {
  let h1 = 0x811c9dc5;
  let out = '';
  for (let round = 0; round < 8; round++) {
    for (let i = 0; i < seed.length; i++) {
      h1 ^= seed.charCodeAt(i) + round * 131;
      h1 = Math.imul(h1, 16777619) >>> 0;
    }
    out += h1.toString(16).padStart(8, '0');
  }
  return out;
}

const ledgerSeed: Omit<LedgerEvent, 'hash' | 'prev' | 'seq'>[] = [
  { at: '20:31:04', actor: 'system', event: 'run.created', detail: `module=INTCALC as_of=${AS_OF}` },
  { at: '20:31:09', actor: 'stage1', event: 'rules.extracted', detail: '6 rules · 4 risk flags' },
  { at: '20:32:41', actor: 'stage2', event: 'contradiction.observed', detail: 'INTCALC.cbl:355-357 vs :366' },
  { at: '20:33:12', actor: 'stage2', event: 'tests.locked', detail: '88 cases · repair 64 / held-out 24' },
  { at: '20:35:50', actor: 'stage3', event: 'parity.mismatch', detail: 'record 47 INT-AMT 10.49 ≠ 10.48' },
  { at: '20:36:22', actor: 'repair', event: 'repair.attempt', detail: 'attempt 2/3 · HALF_EVEN → HALF_UP' },
  { at: '20:37:03', actor: 'stage3', event: 'parity.heldout', detail: '23/24 held-out records match' },
];

export const LEDGER: LedgerEvent[] = (() => {
  let prev = '0'.repeat(64);
  return ledgerSeed.map((e, i) => {
    const hash = fakeHash(prev + JSON.stringify(e));
    const ev = { ...e, seq: i + 1, hash, prev };
    prev = hash;
    return ev;
  });
})();

/** Unrounded intermediate values captured by the runtime trace (preview only). */
export const UNROUNDED: Record<number, string> = { 47: '10.4850', 112: '1,204.6450', 203: 'Feb 2028 · leap year' };
