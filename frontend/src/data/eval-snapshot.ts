/**
 * Verified repository evaluation snapshot from `eval/RESULTS_FINAL_REMEDIATION.md` and
 * `reports/runs/final_remediation/*.jsonl` (final remediation N=5 benchmark + mutation suite).
 *
 * Pre-remediation baseline archive remains untouched in `eval/RESULTS.md` and
 * `reports/runs/*.jsonl`.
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

/** One recorded B2 run: Stage 2 rule predictions beside final held-out parity. */
export interface Stage2PredictionRecord {
  runId: string;
  module: 'INTCALC' | 'VALENGN';
  predicted: number;
  cases: number;
  heldoutMatched: number;
  heldoutTotal: number;
  repairs: number;
  outcome: 'passed_first_time' | 'repaired' | 'escalated';
}

export interface MutationModuleRecord {
  module: 'INTCALC' | 'VALENGN';
  runId: string;
  cases: number;
  cobolKilled: number;
  cobolTested: number;
  cobolInvalid: number;
  javaKilled: number;
  javaTested: number;
  javaSurvived: number;
  javaNoCoverage: number;
  javaMutators: string;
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
  stage2Predictions: Stage2PredictionRecord[];
  mutationByModule: MutationModuleRecord[];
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
    'N=5 final remediation runs x 3 arms (B0, B1, B2) x 2 modules (VALENGN, INTCALC) per eval/PROTOCOL.md section 5 (VALENGN mutation: 10/10 COBOL killed, 66/112 Java PIT in fin-mutation-valengn).',
  totalPromptTokens: 1103954,
  totalCompletionTokens: 373734,
  totalCostUsd: '$1.265524',
  baselineRuns: [
    {
      arm: 'B0',
      module: 'INTCALC',
      runs: 5,
      passed: 0,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 3,
      promptTokens: { median: '12203', min: '12203', max: '12203' },
      completionTokens: { median: '8024', min: '8024', max: '8024' },
      costUsd: { median: '0.023721', min: '0.023721', max: '0.023721' },
      wallTimeMs: { median: '22694', min: '22223', max: '23226' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B0',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '1', min: '1', max: '1' },
      heldoutTotal: 2,
      promptTokens: { median: '7535', min: '7535', max: '7535' },
      completionTokens: { median: '3857', min: '3857', max: '3857' },
      costUsd: { median: '0.011903', min: '0.011903', max: '0.011903' },
      wallTimeMs: { median: '20532', min: '18195', max: '29874' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B1',
      module: 'INTCALC',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '2', min: '2', max: '2' },
      heldoutTotal: 3,
      promptTokens: { median: '54973', min: '54927', max: '55214' },
      completionTokens: { median: '23182', min: '23157', max: '23365' },
      costUsd: { median: '0.074439', min: '0.074371', max: '0.074976' },
      wallTimeMs: { median: '76988', min: '70177', max: '87549' },
      retryCount: { median: '2', min: '2', max: '2' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B1',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '1', min: '1', max: '1' },
      heldoutTotal: 2,
      promptTokens: { median: '7535', min: '7535', max: '7535' },
      completionTokens: { median: '3857', min: '3857', max: '3857' },
      costUsd: { median: '0.011903', min: '0.011903', max: '0.011903' },
      wallTimeMs: { median: '26503', min: '21998', max: '29704' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B2',
      module: 'INTCALC',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '3', min: '0', max: '3' },
      heldoutTotal: 3,
      promptTokens: { median: '78281', min: '78211', max: '146862' },
      completionTokens: { median: '22172', min: '21058', max: '37865' },
      costUsd: { median: '0.078893', min: '0.076129', max: '0.138721' },
      wallTimeMs: { median: '73247', min: '59825', max: '146191' },
      retryCount: { median: '1', min: '1', max: '3' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B2',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '2', min: '2', max: '2' },
      heldoutTotal: 2,
      promptTokens: { median: '33090', min: '33090', max: '33090' },
      completionTokens: { median: '8096', min: '7567', max: '8096' },
      costUsd: { median: '0.030168', min: '0.028845', max: '0.030168' },
      wallTimeMs: { median: '37133', min: '34518', max: '39699' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
  ],
  failures: [
    {
      arm: 'B0',
      module: 'INTCALC',
      runIds: [
        'fin-intcalc-B0-1',
        'fin-intcalc-B0-2',
        'fin-intcalc-B0-3',
        'fin-intcalc-B0-4',
        'fin-intcalc-B0-5',
      ],
      status: 'compile_failed',
      detail: 'IntcalcTranslation.java:169: error: not a statement (0000Main identifier in generated Java)',
    },
    {
      arm: 'B2',
      module: 'INTCALC',
      runIds: ['fin-intcalc-B2-4'],
      status: 'repair_escalated',
      detail:
        'Repair escalated after 3 attempts (0/3 held-out on INTCALC-0004/0005/0010 INT-AMT); 4 of 5 B2 INTCALC runs passed 3/3 held-out',
    },
  ],
  stage2Predictions: [
    { runId: 'fin-intcalc-B2-1', module: 'INTCALC', predicted: 3, cases: 7, heldoutMatched: 3, heldoutTotal: 3, repairs: 1, outcome: 'repaired' },
    { runId: 'fin-intcalc-B2-2', module: 'INTCALC', predicted: 3, cases: 7, heldoutMatched: 3, heldoutTotal: 3, repairs: 1, outcome: 'repaired' },
    { runId: 'fin-intcalc-B2-3', module: 'INTCALC', predicted: 3, cases: 7, heldoutMatched: 3, heldoutTotal: 3, repairs: 1, outcome: 'repaired' },
    { runId: 'fin-intcalc-B2-4', module: 'INTCALC', predicted: 4, cases: 7, heldoutMatched: 0, heldoutTotal: 3, repairs: 3, outcome: 'escalated' },
    { runId: 'fin-intcalc-B2-5', module: 'INTCALC', predicted: 2, cases: 7, heldoutMatched: 3, heldoutTotal: 3, repairs: 3, outcome: 'repaired' },
    { runId: 'fin-valengn-B2-1', module: 'VALENGN', predicted: 5, cases: 7, heldoutMatched: 2, heldoutTotal: 2, repairs: 0, outcome: 'passed_first_time' },
    { runId: 'fin-valengn-B2-2', module: 'VALENGN', predicted: 5, cases: 7, heldoutMatched: 2, heldoutTotal: 2, repairs: 0, outcome: 'passed_first_time' },
    { runId: 'fin-valengn-B2-3', module: 'VALENGN', predicted: 5, cases: 7, heldoutMatched: 2, heldoutTotal: 2, repairs: 0, outcome: 'passed_first_time' },
    { runId: 'fin-valengn-B2-4', module: 'VALENGN', predicted: 5, cases: 7, heldoutMatched: 2, heldoutTotal: 2, repairs: 0, outcome: 'passed_first_time' },
    { runId: 'fin-valengn-B2-5', module: 'VALENGN', predicted: 5, cases: 7, heldoutMatched: 2, heldoutTotal: 2, repairs: 0, outcome: 'passed_first_time' },
  ],
  mutationByModule: [
    { module: 'INTCALC', runId: 'fin-mutation-intcalc', cases: 3, cobolKilled: 18, cobolTested: 18, cobolInvalid: 0, javaKilled: 93, javaTested: 216, javaSurvived: 107, javaNoCoverage: 16, javaMutators: 'DEFAULTS,EXPERIMENTAL_BIG_DECIMAL' },
    { module: 'VALENGN', runId: 'fin-mutation-valengn', cases: 10, cobolKilled: 10, cobolTested: 10, cobolInvalid: 0, javaKilled: 66, javaTested: 112, javaSurvived: 42, javaNoCoverage: 4, javaMutators: 'DEFAULTS,EXPERIMENTAL_BIG_DECIMAL' },
  ],
  mutationRun: {
    runId: 'fin-mutation-intcalc',
    module: 'INTCALC',
    commitSha: '959dddb',
    cases: 3,
    cobolKilled: 18,
    cobolTested: 18,
    cobolInvalid: 0,
    cobolKillRate: '1.0000',
    javaKillRateLabel: '93/216 (0.4306 PIT DEFAULTS,EXPERIMENTAL_BIG_DECIMAL)',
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
