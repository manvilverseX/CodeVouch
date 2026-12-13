/**
 * Verified repository evaluation snapshot from `eval/RESULTS_REMEDIATION.md` and
 * `reports/runs/remediation/*.jsonl` (post-remediation N=5 benchmark + mutation suite).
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
    'N=5 post-remediation runs x 3 arms (B0, B1, B2) x 2 modules (VALENGN, INTCALC) per eval/PROTOCOL.md section 5 (VALENGN mutation: 10/10 COBOL killed in rem-mutation-valengn).',
  totalPromptTokens: 1494634,
  totalCompletionTokens: 502207,
  totalCostUsd: '$1.703913',
  baselineRuns: [
    {
      arm: 'B0',
      module: 'INTCALC',
      runs: 5,
      passed: 0,
      heldoutMatched: { median: '0', min: '0', max: '0' },
      heldoutTotal: 3,
      promptTokens: { median: '12045', min: '12045', max: '12045' },
      completionTokens: { median: '8576', min: '8486', max: '8576' },
      costUsd: { median: '0.025054', min: '0.024828', max: '0.025054' },
      wallTimeMs: { median: '20499', min: '20054', max: '20933' },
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
      promptTokens: { median: '7377', min: '7377', max: '7377' },
      completionTokens: { median: '4833', min: '4787', max: '4833' },
      costUsd: { median: '0.014296', min: '0.014181', max: '0.014296' },
      wallTimeMs: { median: '14889', min: '14637', max: '16540' },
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
      promptTokens: { median: '32704', min: '32703', max: '32877' },
      completionTokens: { median: '17002', min: '16991', max: '17044' },
      costUsd: { median: '0.052316', min: '0.052288', max: '0.052454' },
      wallTimeMs: { median: '41742', min: '40867', max: '47472' },
      retryCount: { median: '1', min: '1', max: '1' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B1',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '1', min: '1', max: '1' },
      heldoutTotal: 2,
      promptTokens: { median: '7377', min: '7377', max: '7377' },
      completionTokens: { median: '4833', min: '4833', max: '4833' },
      costUsd: { median: '0.014296', min: '0.014296', max: '0.014296' },
      wallTimeMs: { median: '14836', min: '14671', max: '14940' },
      retryCount: { median: '0', min: '0', max: '0' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
    {
      arm: 'B2',
      module: 'INTCALC',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '3', min: '3', max: '3' },
      heldoutTotal: 3,
      promptTokens: { median: '145581', min: '145581', max: '145581' },
      completionTokens: { median: '41578', min: '41578', max: '41578' },
      costUsd: { median: '0.147620', min: '0.147620', max: '0.147620' },
      wallTimeMs: { median: '117927', min: '116310', max: '122902' },
      retryCount: { median: '3', min: '3', max: '3' },
      rollbacks: { median: '1', min: '1', max: '1' },
    },
    {
      arm: 'B2',
      module: 'VALENGN',
      runs: 5,
      passed: 5,
      heldoutMatched: { median: '2', min: '2', max: '2' },
      heldoutTotal: 2,
      promptTokens: { median: '93815', min: '93784', max: '93826' },
      completionTokens: { median: '23666', min: '23597', max: '23689' },
      costUsd: { median: '0.087309', min: '0.087138', max: '0.087362' },
      wallTimeMs: { median: '53947', min: '52413', max: '55095' },
      retryCount: { median: '3', min: '3', max: '3' },
      rollbacks: { median: '0', min: '0', max: '0' },
    },
  ],
  failures: [
    {
      arm: 'B0',
      module: 'INTCALC',
      runIds: [
        'rem-intcalc-B0-1',
        'rem-intcalc-B0-2',
        'rem-intcalc-B0-3',
        'rem-intcalc-B0-4',
        'rem-intcalc-B0-5',
      ],
      status: 'compile_failed',
      detail: 'IntcalcTranslation.java: incompatible types: List<Object> cannot be converted to List<Map<String,Object>>',
    },
    {
      arm: 'B2',
      module: 'INTCALC',
      runIds: [
        'rem-intcalc-B2-1',
        'rem-intcalc-B2-2',
        'rem-intcalc-B2-3',
        'rem-intcalc-B2-4',
        'rem-intcalc-B2-5',
      ],
      status: 'repair_escalated',
      detail: 'Achieved 3/3 held-out parity across all 5 runs (rollback=1 preserved passing snapshot); 12-digit repair case overflowed $ mask',
    },
    {
      arm: 'B2',
      module: 'VALENGN',
      runIds: [
        'rem-valengn-B2-1',
        'rem-valengn-B2-2',
        'rem-valengn-B2-3',
        'rem-valengn-B2-4',
        'rem-valengn-B2-5',
      ],
      status: 'repair_escalated',
      detail: 'Achieved 2/2 held-out parity across all 5 runs; repair case VALENGN-0008 differed by leading spaces in DISPLAY banner',
    },
  ],
  mutationRun: {
    runId: 'rem-mutation-intcalc',
    module: 'INTCALC',
    commitSha: 'c26fc2e',
    cases: 3,
    cobolKilled: 18,
    cobolTested: 18,
    cobolInvalid: 0,
    cobolKillRate: '1.0000',
    javaKillRateLabel: '105/240 (0.4375 PIT DEFAULTS,EXPERIMENTAL_BIG_DECIMAL)',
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
