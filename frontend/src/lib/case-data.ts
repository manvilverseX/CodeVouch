import type {
  AuditTrailResponse,
  ChangeUnit,
  ExtractedRule,
  FieldDiff,
  ParityResult,
  RunResponse,
  TokenLedgerEntry,
} from '@/lib/api-types';

/** The error shape every screen renders, whichever call failed. */
export interface CaseError {
  source: 'run' | 'changes' | 'review' | 'audit' | 'probe' | 'runs';
  status: number;
  code: string;
  message: string;
  retryable: boolean;
  attempt: number;
}

/** A place in a bundled COBOL file that a screen asks Trace to show. */
export interface SourceTarget {
  file: string;
  start: number;
  end: number;
  label: string;
  tone: 'info' | 'error';
}

/** One Stage 2 rule prediction that the COBOL program contradicted. */
export interface MissedPrediction {
  caseId: string;
  field: string;
  predicted: string;
  actual: string;
  file: string | null;
  line: number | null;
}

export interface CaseDiff extends FieldDiff {
  caseId: string;
  channel: ParityResult['channel'];
}

export interface CaseFacts {
  /** Why a failed run stopped, from its run_failed ledger event. */
  failure: { code: string; message: string } | null;
  stage2Recorded: boolean;
  passedPredictions: number;
  predictionCases: number;
  missed: MissedPrediction[];
  statementCoverage: number | null;
  paragraphCoverage: number | null;
  /** null when the run predates provenance recording. */
  generatedInputs: number | null;
  generatedOrigins: string[];
  repairCaseIds: string[];
  heldoutCaseIds: string[];
  repairStatus: string | null;
  /** Score of each repair attempt. Empty for runs saved before it was recorded. */
  repairScores: { attempt: number; status: string; passed: number; total: number }[];
  injectionFlags: number;
  parity: ParityResult[];
  diffs: CaseDiff[];
  sealHash: Record<1 | 2 | 3, string | null>;
}

const num = (value: unknown): number | null => {
  const parsed = typeof value === 'string' || typeof value === 'number' ? Number(value) : NaN;
  return Number.isFinite(parsed) ? parsed : null;
};
const strings = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : [];

function missedPrediction(raw: unknown): MissedPrediction | null {
  if (!raw || typeof raw !== 'object') return null;
  const flag = raw as Record<string, unknown>;
  if (typeof flag.case_id !== 'string') return null;
  const source = flag.legacy_source as { file?: unknown; line?: unknown } | null | undefined;
  return {
    caseId: flag.case_id,
    field: String(flag.field ?? ''),
    predicted: String(flag.predicted ?? ''),
    actual: String(flag.actual ?? ''),
    file: typeof source?.file === 'string' ? source.file : null,
    line: typeof source?.line === 'number' ? source.line : null,
  };
}

/** De-duplicate run parity records across change units. A run-level snapshot takes precedence. */
export function dedupeParity(changes: ChangeUnit[], fallback?: RunResponse['parity_results']): ParityResult[] {
  if (fallback && fallback.length > 0) return fallback;
  const seen = new Set<string>();
  const out: ParityResult[] = [];
  for (const ch of changes) {
    for (const p of ch.parity_results ?? []) {
      const k = `${p.case_id}:${p.channel}`;
      if (!seen.has(k)) {
        seen.add(k);
        out.push(p);
      }
    }
  }
  return out;
}

/** Everything the screens show about a run, read only from what the backend returned. */
export function readCase(
  run: RunResponse | null,
  changes: ChangeUnit[],
  audit: AuditTrailResponse | null,
): CaseFacts {
  const events = audit?.events ?? [];
  const event = (type: string) => events.filter((e) => e.event_type === type).pop();
  const s2 = event('stage2_completed')?.payload;
  const s3 = event('stage3_completed')?.payload;

  const parity = dedupeParity(changes, run?.parity_results);

  const failed = run?.status === 'failed' ? events.filter((e) => e.event_type === 'run_failed').pop()?.payload : null;

  return {
    failure: failed ? { code: String(failed.error_code ?? 'UNKNOWN'), message: String(failed.message ?? '') } : null,
    stage2Recorded: Boolean(s2),
    passedPredictions: num(s2?.passed_cases) ?? 0,
    predictionCases: num(s2?.fixture_count) ?? 0,
    missed: (Array.isArray(s2?.mismatch_flags) ? s2.mismatch_flags : [])
      .map(missedPrediction)
      .filter((m): m is MissedPrediction => m !== null),
    statementCoverage: num(s2?.statement_coverage),
    paragraphCoverage: num(s2?.paragraph_coverage),
    generatedInputs: num(s2?.generated_fixture_count),
    generatedOrigins: strings(s2?.generated_origins).map((o) =>
      o === 'boundary' ? 'PIC boundary' : o === 'gemini' ? 'Gemini' : o,
    ),
    repairCaseIds: strings(s3?.repair_case_ids),
    heldoutCaseIds: strings(s3?.heldout_case_ids),
    repairStatus: typeof s3?.repair_status === 'string' ? s3.repair_status : null,
    repairScores: (Array.isArray(s3?.repair_scores) ? s3.repair_scores : [])
      .filter((r: { status?: string }) => r.status !== 'escalated')
      .map((r: Record<string, unknown>) => ({
        attempt: Number(r.attempt),
        status: String(r.status),
        passed: Number(r.passed),
        total: Number(r.total),
      })),
    injectionFlags: events.reduce(
      (sum, e) =>
        sum +
        (Array.isArray(e.payload?.injection_flags) ? e.payload.injection_flags.length : 0) +
        (e.payload?.prompt_injection_flagged === true ? 1 : 0),
      0,
    ),
    parity,
    diffs: parity.flatMap((p) =>
      (p.diffs ?? []).map((d) => ({ ...d, caseId: p.case_id, channel: p.channel })),
    ),
    sealHash: {
      1: event('stage1_completed')?.event_hash ?? null,
      2: event('stage2_completed')?.event_hash ?? null,
      3: event('stage3_completed')?.event_hash ?? null,
    },
  };
}

/**
 * Cases that match out of those compared. A case counts only if every channel matched;
 * skipped cases are left out, so "not compared" never reads as a match.
 */
export function parityScore(parity: ParityResult[], only?: string[]): { ok: number; total: number } {
  const wanted = only ? new Set(only) : null;
  const byCase = new Map<string, boolean>();
  const skipped = new Set<string>();
  for (const p of parity) {
    if (wanted && !wanted.has(p.case_id)) continue;
    if (p.verdict === 'skipped') {
      // A partial channel comparison cannot establish a complete match.
      skipped.add(p.case_id);
      continue;
    }
    byCase.set(p.case_id, (byCase.get(p.case_id) ?? true) && p.verdict === 'match' && !p.diffs?.length);
  }
  for (const id of Array.from(skipped)) {
    if (byCase.has(id)) byCase.set(id, false);
  }
  return { ok: Array.from(byCase.values()).filter(Boolean).length, total: byCase.size };
}

/** The model that answered. Names the requested one too when the provider substituted another. */
export function modelName(entry: TokenLedgerEntry | undefined): string | undefined {
  if (!entry) return undefined;
  const { model, served_model: served } = entry;
  return served && !served.startsWith(model) ? `${served} (asked for ${model})` : model;
}

/** "VALENGN-PIC-0003" -> "PIC-0003" */
export const shortCase = (caseId: string) => caseId.replace(/^[A-Z]+-/, '');

export interface RiskTag {
  label: string;
  cls: string;
}

/** Short, de-duplicated risk labels in the colours the design gives each kind. */
export function riskTags(rules: ExtractedRule[]): RiskTag[] {
  const tags = new Map<string, RiskTag>();
  const add = (label: string, cls: string) => tags.set(label, { label, cls });
  for (const rule of rules) {
    if (rule.category === 'rounding') add('rounding', 'rounding');
    if (rule.category === 'daycount') add('daycount', 'daycount');
    for (const raw of rule.risk_flags ?? []) {
      const flag = raw.toLowerCase();
      if (flag.includes('comment') || flag.includes('contradict')) add('comment ≠ code', 'comment-contradiction');
      else if (flag.includes('clock') || flag.includes('current_date')) add('clock', 'clock');
      else if (flag.includes('comp-3') || flag.includes('comp3')) add('comp-3', 'comp-3');
      else if (flag.includes('ungrounded')) add('name not in source', '');
      else if (flag.includes('linkage_mutation')) add('writes linkage', 'io');
      else if (flag.includes('inject')) add('injection', 'comment-contradiction');
      else add(raw.split(':')[0].replace(/_/g, ' '), '');
    }
  }
  return Array.from(tags.values());
}

export function ledgerTotals(run: RunResponse | null): { tokens: number; costUsd: string } {
  const ledger = run?.token_ledger ?? [];
  const micros = ledger.reduce((sum, e) => {
    const cost = Number.parseFloat(e.estimated_cost_usd);
    return sum + (Number.isFinite(cost) ? Math.round(cost * 1_000_000) : 0);
  }, 0);
  return {
    tokens: ledger.reduce((sum, e) => sum + e.total_tokens, 0),
    costUsd: (micros / 1_000_000).toFixed(4),
  };
}
