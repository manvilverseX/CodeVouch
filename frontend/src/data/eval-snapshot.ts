/**
 * Verified repository evaluation snapshot from `eval/RESULTS.md` and
 * `reports/runs/*.jsonl`.
 *
 * Records all 30 of 30 live N=5 scored runs (5 runs x 3 arms B0/B1/B2 x 2
 * modules VALENGN/INTCALC) alongside 18/18 COBOL mutants killed in
 * `mutation-intcalc-001`.
 */

export interface MutationCaseRecord {
  mutant: string;
  killedBy: string;
  outcome: 'killed' | 'survived' | 'invalid';
}

export interface MedMinMaxStat {
  median: string;
  min: string;
  max: string;
}

export interface BaselineArmSnapshot {
  arm: 'B0' | 'B1' | 'B2';
  module: 'INTCALC' | 'VALENGN';
  runs: number;
  passed: number;
  heldoutMatched: MedMinMaxStat;
  heldoutTotal: number;
  promptTokens: MedMinMaxStat;
  completionTokens: MedMinMaxStat;
  costUsd: MedMinMaxStat;
  wallTimeMs: MedMinMaxStat;
  retryCount: MedMinMaxStat;
  rollbacks: MedMinMaxStat;
}

export interface BaselineFailureGroup {
  arm: 'B0' | 'B1' | 'B2';
  module: 'INTCALC' | 'VALENGN';
  runIds: string[];
  status: 'compile_failed' | 'repair_escalated';
  detail: string;
}

export interface EvalResultsSnapshot {
  scoredRunsRecorded: number;
  scoredRunsTarget: number;
  protocolNote: string;
  totalPromptTokens: number;
  totalCompletionTokens: number;
  totalCostUsd: string;
  baselineRuns: BaselineArmSnapshot[];
  failures: BaselineFailureGroup[];
  mutationRun: {
    runId: string;
    module: string;
    commitSha: string;
    cases: number;
    cobolKilled: number;
    cobolTested: number;
    cobolInvalid: number;
    cobolKillRate: string;
    javaKillRateLabel: string;
    mutants: MutationCaseRecord[];
  };
}

export const EVAL_SNAPSHOT: EvalResultsSnapshot = {
  scoredRunsRecorded: 30,
  scoredRunsTarget: 30,
  protocolNote:
    'N=5 runs x 3 arms (B0, B1, B2) x 2 modules (VALENGN, INTCALC) per eval/PROTOCOL.md section 5.',
  totalPromptTokens: 1037183,
  totalCompletionTokens: 326378,
  totalCostUsd: '$1.127106',
  baselineRuns: [
    {
      arm: 'B0',
      module: 'INTCALC',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 3,
      promptTokens: { median: '11187', min: '11187', max: '11187' },
      completionTokens: { median: '5447', min: '5447', max: '5447' },
      costUsd: { median: '0.016974', min: '0.016974', max: '0.016974' },
      wallTimeMs: { median: '22123', min: '21221', max: '24372' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B0',
      module: 'VALENGN',
      runs: 5,
      passed: 0,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 2,
      promptTokens: { median: '6518', min: '6518', max: '6518' },
      completionTokens: { median: '3372', min: '3372', max: '3372' },
      costUsd: { median: '0.010385', min: '0.010385', max: '0.010385' },
      wallTimeMs: { median: '15014', min: '14588', max: '15831' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B1',
      module: 'INTCALC',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 3,
      promptTokens: { median: '11187', min: '11187', max: '11187' },
      completionTokens: { median: '5447', min: '5447', max: '5447' },
      costUsd: { median: '0.016974', min: '0.016974', max: '0.016974' },
      wallTimeMs: { median: '22547', min: '21441', max: '25447' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B1',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 2,
      promptTokens: { median: '26988', min: '26978', max: '26993' },
      completionTokens: { median: '10359', min: '10297', max: '10359' },
      costUsd: { median: '0.033994', min: '0.033836', max: '0.033995' },
      wallTimeMs: { median: '51399', min: '42299', max: '52384' },
      retryCount: { median: '2', min: '2', max: '2' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B2',
      module: 'INTCALC',
      runs: 5,
      passed: 0,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 3,
      promptTokens: { median: '90642', min: '90642', max: '90642' },
      completionTokens: { median: '24122', min: '24122', max: '24122' },
      costUsd: { median: '0.087498', min: '0.087498', max: '0.087498' },
      wallTimeMs: { median: '61415', min: '56755', max: '62773' },
      retryCount: { median: '3', min: '3', max: '3' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B2',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 2,
      promptTokens: { median: '62902', min: '56141', max: '62902' },
      completionTokens: { median: '17571', min: '14131', max: '17605' },
      costUsd: { median: '0.062798', min: '0.053248', max: '0.062883' },
      wallTimeMs: { median: '97547', min: '93241', max: '112068' },
      retryCount: { median: '3', min: '3', max: '3' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
  ],
  failures: [
    {
      arm: 'B2',
      module: 'INTCALC',
      runIds: [
        'intcalc-live-B2-1',
        'intcalc-live-B2-2',
        'intcalc-live-B2-3',
        'intcalc-live-B2-4',
        'intcalc-live-B2-5',
      ],
      status: 'compile_failed',
      detail: 'Missing java.time.Clock pinning',
    },
    {
      arm: 'B0',
      module: 'VALENGN',
      runIds: [
        'valengn-live-B0-1',
        'valengn-live-B0-2',
        'valengn-live-B0-3',
        'valengn-live-B0-4',
        'valengn-live-B0-5',
      ],
      status: 'compile_failed',
      detail: "ValengnTranslation.java:25: error: ';' expected",
    },
    {
      arm: 'B2',
      module: 'VALENGN',
      runIds: [
        'valengn-live-B2-1',
        'valengn-live-B2-2',
        'valengn-live-B2-3',
        'valengn-live-B2-4',
        'valengn-live-B2-5',
      ],
      status: 'repair_escalated',
      detail: 'Exhausted 3 bounded repair attempts without full repair-split parity',
    },
  ],
  mutationRun: {
    runId: 'mutation-intcalc-001',
    module: 'INTCALC',
    commitSha: '3bae5c5',
    cases: 3,
    cobolKilled: 18,
    cobolTested: 18,
    cobolInvalid: 0,
    cobolKillRate: '1.0000',
    javaKillRateLabel: 'Pending (0/3 held-out INTCALC parity in live runs)',
    mutants: [
      { mutant: 'M-001', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-002', killedBy: 'INTCALC-MUT-003', outcome: 'killed' },
      { mutant: 'M-003', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-004', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-005', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-006', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-007', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-008', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-009', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-010', killedBy: 'INTCALC-MUT-002', outcome: 'killed' },
      { mutant: 'M-011', killedBy: 'INTCALC-MUT-002', outcome: 'killed' },
      { mutant: 'M-012', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-013', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-014', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-015', killedBy: 'INTCALC-MUT-003', outcome: 'killed' },
      { mutant: 'M-016', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-017', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
      { mutant: 'M-018', killedBy: 'INTCALC-MUT-001', outcome: 'killed' },
    ],
  },
};
