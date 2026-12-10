'use client';

import {
  Activity,
  CalendarClock,
  Coins,
  FileWarning,
  HardDrive,
  LocateFixed,
  ShieldAlert,
  Wrench,
} from 'lucide-react';
import type { CodeHighlightTone } from '@/components/CodeEditor';
import type {
  AuditTrailResponse,
  ChangeUnit,
  ExtractedRule,
  RunResponse,
  TokenLedgerEntry,
} from '@/lib/api-types';

export interface SourceJumpTarget {
  file: string;
  start: number;
  end?: number;
  label?: string;
  tone?: CodeHighlightTone;
}

export interface RiskCardProps {
  change: ChangeUnit;
  run: RunResponse;
  linkedRules: ExtractedRule[];
  audit: AuditTrailResponse | null;
  onJumpToSource: (target: SourceJumpTarget) => void;
}

type RiskCategoryBucket = 'money' | 'dates' | 'io' | 'injection' | 'other';

interface CategorizedRiskFlag {
  label: string;
  bucket: RiskCategoryBucket;
}

function classifyRiskFlag(raw: string): RiskCategoryBucket {
  const lower = raw.toLowerCase();
  if (lower.includes('inject') || lower.includes('prompt')) {
    return 'injection';
  }
  if (
    lower.includes('round') ||
    lower.includes('trunc') ||
    lower.includes('comp-3') ||
    lower.includes('decimal') ||
    lower.includes('money') ||
    lower.includes('sign') ||
    lower.includes('amount')
  ) {
    return 'money';
  }
  if (
    lower.includes('date') ||
    lower.includes('daycount') ||
    lower.includes('leap') ||
    lower.includes('clock') ||
    lower.includes('360') ||
    lower.includes('365')
  ) {
    return 'dates';
  }
  if (lower.includes('io') || lower.includes('file') || lower.includes('rpt') || lower.includes('read') || lower.includes('write')) {
    return 'io';
  }
  return 'other';
}

function sumTokenCost(ledger: TokenLedgerEntry[]): { totalTokens: number; totalCostUsd: string } {
  let totalTokens = 0;
  let totalCentsScaled = 0;

  for (const entry of ledger) {
    totalTokens += entry.total_tokens;
    const parsed = Number.parseFloat(entry.estimated_cost_usd);
    if (Number.isFinite(parsed)) {
      totalCentsScaled += Math.round(parsed * 1_000_000);
    }
  }

  return {
    totalTokens,
    totalCostUsd: (totalCentsScaled / 1_000_000).toFixed(6).replace(/0+$/, '').replace(/\.$/, '.00'),
  };
}

function extractInjectionFlagCount(audit: AuditTrailResponse | null): number {
  if (!audit) {
    return 0;
  }
  let count = 0;
  for (const ev of audit.events) {
    const payload = ev.payload;
    if (!payload) {
      continue;
    }
    if (Array.isArray(payload.injection_flags)) {
      count += payload.injection_flags.length;
    }
    if (payload.prompt_injection_flagged === true) {
      count += 1;
    }
  }
  return count;
}

function riskBucketClasses(bucket: RiskCategoryBucket): string {
  switch (bucket) {
    case 'money':
      return 'border-amber-500/40 bg-amber-500/10 text-amber-200';
    case 'dates':
      return 'border-sky-500/40 bg-sky-500/10 text-sky-200';
    case 'io':
      return 'border-purple-500/40 bg-purple-500/10 text-purple-200';
    case 'injection':
      return 'border-rose-500/50 bg-rose-500/15 text-rose-200';
    case 'other':
    default:
      return 'border-slate-700 bg-slate-900 text-slate-300';
  }
}

function riskBucketIcon(bucket: RiskCategoryBucket) {
  switch (bucket) {
    case 'money':
      return <Coins className="h-3 w-3" />;
    case 'dates':
      return <CalendarClock className="h-3 w-3" />;
    case 'io':
      return <HardDrive className="h-3 w-3" />;
    case 'injection':
      return <ShieldAlert className="h-3 w-3" />;
    case 'other':
    default:
      return <FileWarning className="h-3 w-3" />;
  }
}

/**
 * Phase 3 Per-Change Risk Card surfacing rule linkage, clickable file:line
 * targets (including copybooks), covering tests, mutation/repair telemetry,
 * token/cost totals, and categorized risk flags.
 */
export function RiskCard({
  change,
  run,
  linkedRules,
  audit,
  onJumpToSource,
}: RiskCardProps) {
  const parityResults = change.parity_results ?? [];
  const coveringCases = Array.from(new Set(parityResults.map((item) => item.case_id)));
  const mismatchDiffCount = parityResults.reduce(
    (sum, item) => sum + (item.diffs?.length ?? 0),
    0,
  );

  // Deduplicate clickable file:line references across ChangeUnit.legacy_lines,
  // linked ExtractedRule.lines, and FieldDiff.legacy_source (including .cpy files).
  const sourceRefs: SourceJumpTarget[] = [];
  const seenRefKeys = new Set<string>();

  const pushRef = (target: SourceJumpTarget) => {
    const end = target.end ?? target.start;
    const key = `${target.file.toUpperCase()}:${target.start}-${end}`;
    if (!seenRefKeys.has(key)) {
      seenRefKeys.add(key);
      sourceRefs.push({ ...target, end });
    }
  };

  for (const res of parityResults) {
    for (const diff of res.diffs ?? []) {
      if (diff.legacy_source) {
        pushRef({
          file: diff.legacy_source.file,
          start: diff.legacy_source.line,
          end: diff.legacy_source.line,
          label: `${res.case_id} · ${diff.field} (${diff.kind})`,
          tone: 'error',
        });
      }
    }
  }

  for (const range of change.legacy_lines ?? []) {
    pushRef({
      file: range.file,
      start: range.start,
      end: range.end,
      tone: 'info',
    });
  }

  for (const rule of linkedRules) {
    for (const range of rule.lines) {
      pushRef({
        file: range.file,
        start: range.start,
        end: range.end,
        label: rule.rule_id,
        tone: (rule.risk_flags?.length ?? 0) > 0 ? 'risk' : 'info',
      });
    }
  }

  // Aggregate categorized risk flags without inventing unsupported metrics.
  const categorizedFlags: CategorizedRiskFlag[] = [];
  const seenFlagLabels = new Set<string>();

  const addFlag = (label: string, bucket?: RiskCategoryBucket) => {
    const trimmed = label.trim();
    if (!trimmed || seenFlagLabels.has(trimmed.toLowerCase())) {
      return;
    }
    seenFlagLabels.add(trimmed.toLowerCase());
    categorizedFlags.push({
      label: trimmed,
      bucket: bucket ?? classifyRiskFlag(trimmed),
    });
  };

  for (const rule of linkedRules) {
    if (rule.category === 'rounding') {
      addFlag('category:rounding', 'money');
    } else if (rule.category === 'daycount') {
      addFlag('category:daycount', 'dates');
    } else if (rule.category === 'io') {
      addFlag('category:io', 'io');
    }
    for (const flag of rule.risk_flags ?? []) {
      addFlag(flag);
    }
  }

  for (const res of parityResults) {
    for (const diff of res.diffs ?? []) {
      addFlag(`diff:${diff.kind}`, classifyRiskFlag(diff.kind));
    }
  }

  const injectionCount = extractInjectionFlagCount(audit);
  if (injectionCount > 0) {
    addFlag(`prompt_injection (${injectionCount} flagged)`, 'injection');
  }

  const ledger = run.token_ledger ?? [];
  const { totalTokens, totalCostUsd } = sumTokenCost(ledger);
  const repairAttempts = run.repair_attempts ?? 0;

  return (
    <section
      aria-label={`Risk Card for ${change.change_id}`}
      className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-950/80 p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-amber-400" />
          <h5 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Per-Change Risk Card
          </h5>
        </div>
        <span className="font-mono text-[11px] text-slate-400">
          {change.rule_ids?.length ?? 0} linked rule(s) · {sourceRefs.length} source ref(s)
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2.5">
          <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
            Covering Tests
          </div>
          <div className="mt-0.5 font-mono text-xs font-semibold text-slate-100">
            {coveringCases.length > 0
              ? `${coveringCases.length} case${coveringCases.length === 1 ? '' : 's'} (${mismatchDiffCount} diffs)`
              : '0 (Pending)'}
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2.5">
          <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
            Mutants Killed
          </div>
          <div
            className="mt-0.5 font-mono text-xs font-semibold text-slate-300"
            title="Not reported in RunResponse / ChangeUnit OpenAPI schema"
          >
            N/A (Not in API)
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2.5">
          <div className="flex items-center gap-1 text-[10px] font-mono uppercase tracking-wider text-slate-400">
            <Wrench className="h-3 w-3" />
            Repair Attempts
          </div>
          <div className="mt-0.5 font-mono text-xs font-semibold text-slate-100">
            {repairAttempts === 0 ? '0 (Not run)' : `${repairAttempts}`}
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2.5">
          <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
            Tokens / Est. Cost
          </div>
          <div className="mt-0.5 font-mono text-xs font-semibold text-slate-100">
            {ledger.length > 0 ? `${totalTokens.toLocaleString()} · $${totalCostUsd}` : 'N/A'}
          </div>
        </div>
      </div>

      <div className="space-y-1.5">
        <div className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
          Risk Flags (Money/Rounding · Dates · I/O · Prompt Injection)
        </div>
        {categorizedFlags.length === 0 ? (
          <p className="text-xs text-slate-500">No risk flags reported for this ChangeUnit.</p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {categorizedFlags.map((flag) => (
              <span
                key={`${change.change_id}-${flag.label}`}
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[11px] ${riskBucketClasses(
                  flag.bucket,
                )}`}
              >
                {riskBucketIcon(flag.bucket)}
                {flag.label}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-1.5">
        <div className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
          Clickable Source References (.cbl &amp; .cpy)
        </div>
        {sourceRefs.length === 0 ? (
          <p className="text-xs text-slate-500">No line ranges attached.</p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {sourceRefs.map((ref) => {
              const rangeLabel =
                ref.end && ref.end !== ref.start
                  ? `${ref.file}:${ref.start}-${ref.end}`
                  : `${ref.file}:${ref.start}`;
              const isCopybook = ref.file.toLowerCase().endsWith('.cpy');
              return (
                <button
                  key={`${change.change_id}-jump-${rangeLabel}`}
                  type="button"
                  onClick={() => onJumpToSource(ref)}
                  title={`Jump to ${rangeLabel} in COBOL source viewer`}
                  className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 font-mono text-[11px] transition ${
                    ref.tone === 'error'
                      ? 'border-rose-500/40 bg-rose-500/10 text-rose-200 hover:bg-rose-500/20'
                      : isCopybook
                        ? 'border-purple-500/40 bg-purple-500/10 text-purple-200 hover:bg-purple-500/20'
                        : 'border-sky-500/40 bg-sky-500/10 text-sky-200 hover:bg-sky-500/20'
                  }`}
                >
                  <LocateFixed className="h-3 w-3" />
                  <span>{rangeLabel}</span>
                  {ref.label && <span className="text-[10px] opacity-75">({ref.label})</span>}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}

export default RiskCard;
