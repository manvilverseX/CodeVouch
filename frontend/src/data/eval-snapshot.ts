/**
 * Verified repository evaluation snapshot from `eval/RESULTS.md` and
 * `reports/runs/mutation-intcalc-001.jsonl`.
 *
 * Never fabricate B0/B1/B2 scores: `eval/RESULTS.md` currently records 0 of 30
 * live N=5 scored runs pending Phase 4B execution, alongside 18/18 COBOL
 * mutants killed in `mutation-intcalc-001`.
 */

export interface MutationCaseRecord {
  mutant: string;
  killedBy: string;
  outcome: 'killed' | 'survived' | 'invalid';
}

export interface EvalResultsSnapshot {
  scoredRunsRecorded: number;
  scoredRunsTarget: number;
  protocolNote: string;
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
  scoredRunsRecorded: 0,
  scoredRunsTarget: 30,
  protocolNote:
    'N=5 runs x 3 arms (B0, B1, B2) x 2 modules (VALENGN, INTCALC) per eval/PROTOCOL.md section 5.',
  mutationRun: {
    runId: 'mutation-intcalc-001',
    module: 'INTCALC',
    commitSha: '3bae5c5',
    cases: 3,
    cobolKilled: 18,
    cobolTested: 18,
    cobolInvalid: 0,
    cobolKillRate: '1.0000',
    javaKillRateLabel: 'Pending (awaiting live translated INTCALC)',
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
