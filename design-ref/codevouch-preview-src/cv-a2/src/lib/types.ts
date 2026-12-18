/**
 * Preview-only types that mirror the cross-team contracts (C3, C4, C5, C9).
 * When merging into the real frontend, replace these with the generated
 * types in `src/types/api.d.ts` (openapi-typescript) — never retype contracts.
 */

export type Module = 'INTCALC' | 'VALENGN';

/** C4 · 1-based physical line in the pinned file. */
export interface SourceRef {
  file: string;
  line: number;
}

export type RiskFlag = 'rounding' | 'daycount' | 'clock' | 'comp-3' | 'comment-contradiction' | 'io';

/** Stage 1 output: a rule extracted from executable statements. */
export interface Rule {
  id: string; // R-<MODULE>-NNN (C5)
  statement: string;
  lines: { file: string; start: number; end: number };
  category: 'rounding' | 'daycount' | 'validation' | 'tiering' | 'status' | 'io';
  risk: RiskFlag[];
  confidence: number;
}

/** C3 · Parity diff entry. */
export interface Diff {
  record: number;
  field: string;
  pic: string;
  legacy: string;
  candidate: string;
  kind: 'rounding' | 'truncation' | 'sign' | 'date' | 'whitespace' | 'other';
  legacy_source: SourceRef;
}

export interface ParityResult {
  case_id: string;
  channel: 'INTEREST.RPT' | 'stdout' | 'linkage';
  verdict: 'match' | 'mismatch' | 'legacy_error' | 'candidate_error';
  diffs: Diff[];
}

/** C9 · Review state machine. */
export type ReviewState = 'proposed' | 'checked' | 'accepted' | 'edited' | 'rechecked' | 'rejected';

export interface ChangeUnit {
  id: string; // C-<run>-NNN
  title: string;
  paragraph: string;
  cobol: SourceRef & { end: number };
  java: { file: string; start: number; end: number };
  state: ReviewState;
  evidence: { label: string; value: string; tone: 'ok' | 'warn' | 'bad' }[];
  risk: RiskFlag[];
  javaSnippet: string;
  note: string;
}

export interface CodeLine {
  n: number;
  text: string;
  kind?: 'comment' | 'code' | 'blank';
}

export interface ThreadLink {
  cobol: number;
  java: number;
  status: 'match' | 'mismatch' | 'repaired';
}

export interface ArmResult {
  arm: 'B0' | 'B1' | 'B2';
  label: string;
  blurb: string;
  parity: number; // fraction of held-out records with observed parity
  runs: { ok: number; failed: number };
  wallMin: number;
  tokensK: number;
  costInr: number;
}

export interface LedgerEvent {
  seq: number;
  at: string;
  actor: string;
  event: string;
  detail: string;
  hash: string;
  prev: string;
}
