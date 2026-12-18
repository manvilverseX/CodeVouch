/**
 * Single register of what works, what is limited, and what is unfinished.
 * Every status label in the UI reads from here, so a feature cannot be described
 * one way in the workspace and another way in the About view.
 *
 * Before moving an entry to `implemented`, record the evidence in `note`.
 */
export type FeatureStatus = 'implemented' | 'under_development' | 'experimental';

export interface FeatureStatusEntry {
  name: string;
  status: FeatureStatus;
  note: string;
}

export const FEATURE_STATUS = {
  ruleExtraction: {
    name: 'Business-rule extraction',
    status: 'implemented',
    note: 'Rules carry 1-based COBOL line ranges and are checked against symbols declared in the source.',
  },
  sourceNavigation: {
    name: 'Clickable COBOL source lines',
    status: 'implemented',
    note: 'Rule, difference, and risk references open the cited line in the bundled program or copybook.',
  },
  cobolOracle: {
    name: 'COBOL characterization',
    status: 'implemented',
    note: 'The unmodified COBOL runs in a GnuCOBOL sandbox to record actual behavior and line coverage.',
  },
  valengnParity: {
    name: 'VALENGN translation and parity',
    status: 'implemented',
    note: 'All 5 recorded B2 runs matched COBOL on 2 of 2 held-out inputs.',
  },
  boundedRepair: {
    name: 'Bounded repair loop',
    status: 'implemented',
    note: 'At most 3 attempts per issue. A run that still differs is escalated, not hidden.',
  },
  humanReview: {
    name: 'Accept, edit, or reject each change',
    status: 'implemented',
    note: 'Splits Java by @cobol paragraph markers into separate units with checked COBOL links; editing one unit re-runs the whole program and marks accepted neighbours rechecked. Accepting unverified output requires a typed reason.',
  },
  auditChain: {
    name: 'SHA-256 audit chain',
    status: 'implemented',
    note: 'Each event stores the hash of the one before it. The backend re-checks the chain on every read.',
  },
  faultRecovery: {
    name: 'Fault injection and recovery',
    status: 'implemented',
    note: 'Simulates rate limits, outages, timeouts, malformed JSON, and prompt injection in dev and demo modes.',
  },
  recordedBenchmark: {
    name: 'Recorded B0/B1/B2 benchmark',
    status: 'implemented',
    note: '30 scored runs with time, tokens, and list-price-equivalent cost. Failures are included. Newer prompt updates and fixtures_v2 await a live suite.',
  },
  intcalcParity: {
    name: 'INTCALC translation and parity',
    status: 'experimental',
    note: 'Results vary between runs: 4 of 5 recorded B2 runs matched all 3 held-out inputs; 1 was escalated after 3 repairs and matched none. The live run of 13 December 2026 was also escalated, with 5 of 6 held-out inputs matching.',
  },
  stage2Predictions: {
    name: 'Gemini expected-output predictions',
    status: 'experimental',
    note: 'Measured apart from final parity. Recorded B2 runs predicted 2 to 4 of 7 INTCALC cases and 5 of 7 VALENGN cases correctly.',
  },
  generatedStage2Inputs: {
    name: 'Generated Stage 2 inputs',
    status: 'experimental',
    note: 'Adds PIC-boundary and Gemini-written inputs to a live run. The recorded benchmark used the fixed inputs only.',
  },
  liveBaselineArm: {
    name: 'Arm selection for live runs',
    status: 'implemented',
    note: 'Live web runs accept B2 only (B0/B1 are disabled and rejected by the API with HTTP 422). Run genuine B0/B1/B2 comparisons via eval.run_benchmark --live.',
  },
  vertexAi: {
    name: 'Live Vertex AI integration',
    status: 'under_development',
    note: 'The code path and configuration exist, but live Vertex execution has not yet been verified with an authenticated GCP project.',
  },
  secondAnnotator: {
    name: 'Second-annotator ground truth (C6)',
    status: 'under_development',
    note: "Blind annotation packets exist. The second human annotator's completed labels and reconciliation are still pending, so rule precision and recall are not reported.",
  },
  fixtureDurability: {
    name: 'Durable fixtures for edit re-verification',
    status: 'implemented',
    note: 'Inputs are saved with each run and reused after a restart. If they are missing, the edit is refused instead of checked against other inputs.',
  },
  perChangeMutation: {
    name: 'Mutation results per change',
    status: 'under_development',
    note: 'Mutation testing runs as a separate recorded suite. The API does not report it for individual changes.',
  },
} as const satisfies Record<string, FeatureStatusEntry>;

export type FeatureId = keyof typeof FEATURE_STATUS;

export const FEATURE_STATUS_LABEL: Record<FeatureStatus, string> = {
  implemented: 'Implemented',
  experimental: 'Experimental / Limited',
  under_development: 'Under Development',
};

export const FEATURE_STATUS_MEANING: Record<FeatureStatus, string> = {
  implemented: 'Built and checked against tests or recorded runs.',
  experimental: 'Available, with known limits or results that vary.',
  under_development: 'Incomplete, not fully integrated, or awaiting validation.',
};

export const FEATURE_STATUS_ORDER: FeatureStatus[] = [
  'implemented',
  'experimental',
  'under_development',
];
