'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Code2,
  Edit3,
  FileCheck2,
  Loader2,
  LocateFixed,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react';
import CodeEditor from '@/components/CodeEditor';
import { FeatureStatusNote } from '@/components/FeatureStatusBadge';
import RiskCard, { type SourceJumpTarget } from '@/components/RiskCard';
import { EmptyState } from '@/components/WorkspaceStates';
import type {
  AuditTrailResponse,
  ChangeReviewRequest,
  ChangeUnit,
  ExtractedRule,
  ParityResult,
  RunResponse,
} from '@/lib/api-types';
import { formatDuration, plural } from '@/lib/format';

export interface PerChangeReviewUiState {
  isSubmitting: boolean;
  success?: {
    action: ChangeReviewRequest['action'];
    state: ChangeUnit['state'];
    reverifyTriggered: boolean;
    auditHeadHash?: string | null;
    auditEventCount: number;
  };
  error?: {
    status?: number;
    code: string;
    message: string;
    retryable: boolean;
    attempt: number;
  };
}

export type ParityOverallStatus =
  | 'not_run'
  | 'unavailable'
  | 'skipped'
  | 'match_confirmed'
  | 'match_unconfirmed'
  | 'mismatch'
  | 'error';

export function summarizeParityResults(
  run: RunResponse | null,
  parityResults: ParityResult[],
  compareLegacyEnabled = true,
): {
  status: ParityOverallStatus;
  matchCount: number;
  mismatchCount: number;
  errorCount: number;
  skippedCount: number;
} {
  if (!run) {
    return {
      status: 'not_run',
      matchCount: 0,
      mismatchCount: 0,
      errorCount: 0,
      skippedCount: 0,
    };
  }
  if (parityResults.length === 0) {
    return {
      status: 'unavailable',
      matchCount: 0,
      mismatchCount: 0,
      errorCount: 0,
      skippedCount: 0,
    };
  }
  let matchCount = 0;
  let mismatchCount = 0;
  let errorCount = 0;
  let skippedCount = 0;
  for (const item of parityResults) {
    if (item.verdict === 'match') {
      matchCount += 1;
    } else if (item.verdict === 'mismatch') {
      mismatchCount += 1;
    } else if (item.verdict === 'skipped') {
      skippedCount += 1;
    } else {
      errorCount += 1;
    }
  }
  if (errorCount > 0) {
    return { status: 'error', matchCount, mismatchCount, errorCount, skippedCount };
  }
  if (mismatchCount > 0) {
    return { status: 'mismatch', matchCount, mismatchCount, errorCount, skippedCount };
  }
  if (skippedCount > 0) {
    return { status: 'skipped', matchCount, mismatchCount, errorCount, skippedCount };
  }
  return {
    status: compareLegacyEnabled ? 'match_confirmed' : 'match_unconfirmed',
    matchCount,
    mismatchCount,
    errorCount,
    skippedCount,
  };
}

function formatLineRanges(lines: ExtractedRule['lines'] | ChangeUnit['legacy_lines']): string {
  if (!lines || lines.length === 0) {
    return 'None';
  }
  return lines.map((range) => `${range.file}:${range.start}-${range.end}`).join(', ');
}

function validateEditedJava(draft: string, original: string): string | null {
  if (!draft.trim()) {
    return 'Edited Java code cannot be empty.';
  }
  if (draft === original) {
    return 'Modify the Java code before submitting for re-verification.';
  }
  if (!/\b(class|interface|enum|record)\s+[A-Za-z_][A-Za-z0-9_]*/.test(draft)) {
    return 'Edited Java code must include a valid Java type declaration (e.g. class Name).';
  }
  return null;
}

function verdictBadgeClasses(verdict: ParityResult['verdict']): string {
  switch (verdict) {
    case 'match':
      return 'border-emerald-400/35 bg-ok-bg text-emerald-200';
    case 'mismatch':
      return 'border-amber-300/35 bg-warn-bg text-amber-200';
    case 'skipped':
      return 'border-bone/25 bg-well text-sand';
    case 'legacy_error':
    case 'candidate_error':
      return 'border-rose-300/40 bg-err-bg text-rose-200';
  }
}

function changeStateBadgeClasses(state: ChangeUnit['state']): string {
  switch (state) {
    case 'accepted':
      return 'border-emerald-400/35 bg-ok-bg text-emerald-200';
    case 'rejected':
      return 'border-rose-300/40 bg-err-bg text-rose-200';
    case 'rechecked':
    case 'checked':
      return 'border-bone/40 bg-raised text-phosphor';
    case 'edited':
    case 'proposed':
      return 'border-amber-300/35 bg-warn-bg text-amber-200';
  }
}

export function ParityResultList({
  results,
  compareLegacyEnabled = true,
  onJumpToSource,
  compact = false,
}: {
  results: ParityResult[];
  compareLegacyEnabled?: boolean;
  onJumpToSource?: (target: SourceJumpTarget) => void;
  compact?: boolean;
}) {
  if (results.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-bone/20 bg-well px-3.5 py-2.5 text-xs text-sand">
        No ParityResult records returned yet (pending / comparison unavailable).
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {results.map((result, idx) => {
        const diffs = result.diffs ?? [];
        return (
          <div
            key={`${result.case_id}-${result.channel}-${idx}`}
            className={`flex flex-col gap-2.5 rounded-xl border border-bone/15 bg-panel ${
              compact ? 'p-3.5' : 'p-4'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-semibold text-bone">
                  {result.case_id}
                </span>
                <span className="rounded border border-bone/20 bg-well px-2 py-0.5 font-mono text-[11px] text-sand">
                  channel: {result.channel}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-sm border px-2.5 py-0.5 font-mono text-[11px] font-medium ${verdictBadgeClasses(
                    result.verdict,
                  )}`}
                >
                  verdict: {result.verdict}
                </span>
                {result.verdict === 'match' && !compareLegacyEnabled && (
                  <span className="rounded-sm border border-amber-300/35 bg-warn-bg px-2.5 py-0.5 font-mono text-[10px] font-medium text-amber-200">
                    Legacy Compare Disabled
                  </span>
                )}
              </div>
            </div>

            {diffs.length === 0 ? (
              <p className="text-xs text-sand">
                {result.verdict === 'skipped'
                  ? 'Legacy comparison was skipped for this fixture.'
                  : result.verdict === 'match'
                    ? compareLegacyEnabled
                      ? '0 field diffs observed with compare_legacy enabled.'
                      : '0 field diffs returned (Java execution only; compare_legacy=false).'
                    : `0 field diffs attached (verdict: ${result.verdict}).`}
              </p>
            ) : (
              <div className="overflow-x-auto rounded-lg border border-bone/15 bg-well">
                <table className="w-full text-left font-mono text-xs">
                  <thead className="border-b border-bone/15 bg-well text-[11px] uppercase text-ash">
                    <tr>
                      <th className="px-3 py-2">Rec</th>
                      <th className="px-3 py-2">Field</th>
                      <th className="px-3 py-2">PIC</th>
                      <th className="px-3 py-2">Kind</th>
                      <th className="px-3 py-2">COBOL Legacy</th>
                      <th className="px-3 py-2">Java Candidate</th>
                      <th className="px-3 py-2">Sources</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-bone/10 text-bone">
                    {diffs.map((diff, diffIdx) => (
                      <tr key={`${result.case_id}-diff-${diffIdx}`}>
                        <td className="px-3 py-2">{diff.record}</td>
                        <td className="px-3 py-2 font-semibold">{diff.field}</td>
                        <td className="px-3 py-2 text-ash">{diff.pic}</td>
                        <td className="px-3 py-2 font-medium text-amber-200">{diff.kind}</td>
                        <td className="px-3 py-2 text-sand">{diff.legacy}</td>
                        <td className="px-3 py-2 font-semibold text-rose-200">{diff.candidate}</td>
                        <td className="px-3 py-2 text-[11px] text-ash">
                          {diff.legacy_source ? (
                            onJumpToSource ? (
                              <button
                                type="button"
                                onClick={() =>
                                  onJumpToSource({
                                    file: diff.legacy_source!.file,
                                    start: diff.legacy_source!.line,
                                    end: diff.legacy_source!.line,
                                    label: `${result.case_id} · ${diff.field}`,
                                    tone: 'error',
                                  })
                                }
                                className="inline-flex items-center gap-1 rounded border border-rose-300/40 bg-err-bg px-1.5 py-0.5 text-rose-200 transition hover:bg-err-hover"
                              >
                                <LocateFixed className="h-3 w-3" />
                                {diff.legacy_source.file}:{diff.legacy_source.line}
                              </button>
                            ) : (
                              `${diff.legacy_source.file}:${diff.legacy_source.line}`
                            )
                          ) : (
                            '—'
                          )}
                          {' / '}
                          {diff.candidate_source
                            ? `${diff.candidate_source.file}:${diff.candidate_source.line}`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

export interface Stage1RulesPanelProps {
  run: RunResponse | null;
  rules: ExtractedRule[];
  audit: AuditTrailResponse | null;
  onJumpToSource: (target: SourceJumpTarget) => void;
}

/**
 * Stage 1 panel displaying real ExtractedRule records with
 * prompt-injection alerts and clickable `file:line` references.
 */
export function Stage1RulesPanel({
  run,
  rules,
  audit,
  onJumpToSource,
}: Stage1RulesPanelProps) {
  if (!run) {
    return (
      <EmptyState
        title="Stage 1 pending — no run executed yet"
        description="Start a verification run to extract business rules from the selected COBOL module."
      />
    );
  }

  if (rules.length === 0) {
    return (
      <EmptyState
        title="No business rules returned"
        description={`Run ${run.run_id} returned 0 ExtractedRule items for ${run.module}.`}
      />
    );
  }

  const verifiedCount = rules.filter((rule) => rule.static_verified).length;
  const injectionEvents = (audit?.events ?? []).filter((ev) => {
    const payload = ev.payload;
    if (!payload) {
      return false;
    }
    return (
      (Array.isArray(payload.injection_flags) && payload.injection_flags.length > 0) ||
      payload.prompt_injection_flagged === true
    );
  });

  return (
    <div className="flex flex-col gap-4">
      {injectionEvents.length > 0 && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-300/40 bg-err-bg p-3.5 text-xs text-rose-100"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-200" />
          <div>
            <p className="font-semibold">Prompt-Injection Guard Triggered (C12)</p>
            <p className="text-rose-200/90">
              Untrusted comment directive detected in COBOL input and recorded in the audit ledger.
              Rules below were extracted from executable statements only.
            </p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold text-bone">
            Stage 1: Extracted Business Rules ({rules.length})
          </h3>
          <p className="text-xs text-sand">
            Declared-symbol check passed for {verifiedCount} of {plural(rules.length, 'rule')}
          </p>
        </div>
        <span className="rounded-sm border border-emerald-400/35 bg-ok-bg px-2.5 py-0.5 font-mono text-[11px] font-medium text-emerald-200">
          {verifiedCount} of {rules.length} symbol-checked
        </span>
      </div>

      <FeatureStatusNote feature="secondAnnotator" />

      <div className="space-y-3">
        {rules.map((rule) => (
          <article
            key={rule.rule_id}
            className="flex flex-col gap-2.5 rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md p-4 shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded border border-bone bg-bone px-2 py-0.5 font-mono text-xs font-semibold text-void">
                  {rule.rule_id}
                </span>
                <span className="rounded border border-bone/20 bg-well px-2 py-0.5 font-mono text-[11px] uppercase text-sand">
                  {rule.category}
                </span>
                {rule.lines.map((range, idx) => (
                  <button
                    key={`${rule.rule_id}-line-${idx}`}
                    type="button"
                    onClick={() =>
                      onJumpToSource({
                        file: range.file,
                        start: range.start,
                        end: range.end,
                        label: rule.rule_id,
                        tone: (rule.risk_flags?.length ?? 0) > 0 ? 'risk' : 'info',
                      })
                    }
                    className="inline-flex items-center gap-1 rounded border border-bone/30 bg-well px-2 py-0.5 font-mono text-[11px] text-phosphor transition hover:bg-raised"
                  >
                    <LocateFixed className="h-3 w-3" />
                    {range.file}:{range.start}-{range.end}
                  </button>
                ))}
              </div>

              <span
                className={`inline-flex items-center gap-1 rounded-sm border px-2.5 py-0.5 text-[11px] font-medium ${
                  rule.static_verified
                    ? 'border-emerald-400/35 bg-ok-bg text-emerald-200'
                    : 'border-amber-300/35 bg-warn-bg text-amber-200'
                }`}
              >
                {rule.static_verified ? (
                  <>
                    <CheckCircle2 className="h-3 w-3" />
                    static_verified: true
                  </>
                ) : (
                  <>
                    <AlertCircle className="h-3 w-3" />
                    static_verified: false
                  </>
                )}
              </span>
            </div>

            <p className="text-sm leading-relaxed text-bone">{rule.statement}</p>

            {rule.risk_flags && rule.risk_flags.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-mono text-[11px] uppercase tracking-wider text-amber-200">
                  Risk flags:
                </span>
                {rule.risk_flags.map((flag, idx) => (
                  <span
                    key={`${rule.rule_id}-flag-${idx}`}
                    className="rounded border border-amber-300/30 bg-warn-bg px-2 py-0.5 font-mono text-[11px] text-amber-100"
                  >
                    {flag}
                  </span>
                ))}
              </div>
            )}

            {rule.verified_symbols && rule.verified_symbols.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ash">
                <span className="font-mono uppercase tracking-wider text-ash">Symbols:</span>
                {rule.verified_symbols.map((sym) => (
                  <code
                    key={`${rule.rule_id}-sym-${sym}`}
                    className="rounded border border-bone/15 bg-well px-1.5 py-0.5 font-mono text-phosphor"
                  >
                    {sym}
                  </code>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

export interface Stage2ParityPanelProps {
  run: RunResponse | null;
  parityResults: ParityResult[];
  audit?: AuditTrailResponse | null;
  compareLegacyEnabled: boolean;
  onJumpToSource: (target: SourceJumpTarget) => void;
}

/**
 * Stage 2/3 Parity panel rendering real backend verdicts,
 * Stage 2 COBOL characterization & -ftraceall coverage from audit events,
 * field-level comparisons, and token ledger without fabricating evidence.
 */
export function Stage2ParityPanel({
  run,
  parityResults,
  audit,
  compareLegacyEnabled,
  onJumpToSource,
}: Stage2ParityPanelProps) {
  if (!run) {
    return (
      <EmptyState
        title="Stage 2 pending — no run executed yet"
        description="Execute a live run to inspect fixture verdicts, output channels, and execution telemetry."
      />
    );
  }

  const summary = summarizeParityResults(run, parityResults, compareLegacyEnabled);

  const bannerConfig = (() => {
    switch (summary.status) {
      case 'unavailable':
        return {
          tone: 'border-amber-300/35 bg-warn-bg/80 text-amber-100',
          icon: <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-200" />,
          title: 'Comparison Unavailable / Pending',
          body: 'The backend has not returned any ParityResult records for this run yet.',
          statusLabel: 'Unavailable / Pending',
          statusColor: 'text-amber-200',
        };
      case 'skipped':
        return {
          tone: 'border-amber-300/35 bg-warn-bg/80 text-amber-100',
          icon: <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-200" />,
          title: `Legacy Comparison Skipped (${summary.skippedCount} of ${parityResults.length})`,
          body: 'Backend reported ParityVerdict "skipped". Enable compare_legacy=true to execute COBOL-vs-Java comparison.',
          statusLabel: `Skipped (${summary.skippedCount})`,
          statusColor: 'text-amber-200',
        };
      case 'error':
        return {
          tone: 'border-rose-300/40 bg-err-bg text-rose-100',
          icon: <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-200" />,
          title: `Execution Failed (${summary.errorCount} result${summary.errorCount === 1 ? '' : 's'})`,
          body: 'One or more fixtures returned legacy_error or candidate_error. Inspect diagnostics below and click any file:line link to inspect COBOL source.',
          statusLabel: `Execution Error (${summary.errorCount})`,
          statusColor: 'text-rose-200',
        };
      case 'mismatch':
        return {
          tone: 'border-amber-300/35 bg-warn-bg/80 text-amber-100',
          icon: <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-200" />,
          title: `Differences Detected (${summary.mismatchCount} of ${parityResults.length})`,
          body: 'The backend reported field differences between legacy COBOL and candidate Java outputs. Click any legacy_source link below to inspect that line.',
          statusLabel: `Differences (${summary.mismatchCount})`,
          statusColor: 'text-amber-200',
        };
      case 'match_confirmed':
        return {
          tone: 'border-emerald-400/35 bg-ok-bg text-emerald-100',
          icon: <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />,
          title: `Outputs Match: ${summary.matchCount}/${parityResults.length} (compare_legacy=true)`,
          body: 'Backend executed with compare_legacy=true and returned 0 field diffs on the reported fixtures.',
          statusLabel: `Outputs Match (${summary.matchCount})`,
          statusColor: 'text-emerald-200',
        };
      case 'match_unconfirmed':
      default:
        return {
          tone: 'border-bone/30 bg-panel text-bone',
          icon: <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-phosphor" />,
          title: `Comparison Unavailable · Java Execution Only (${summary.matchCount}/${parityResults.length})`,
          body: 'Run executed with compare_legacy=false; Java compiled and ran cleanly, but COBOL-vs-Java comparison was not run.',
          statusLabel: `Java Only (${summary.matchCount}) · Uncompared`,
          statusColor: 'text-phosphor',
        };
    }
  })();

  const stage2Event = (audit?.events ?? []).find((ev) => ev.event_type === 'stage2_completed');
  const stage2Payload = stage2Event?.payload as Record<string, unknown> | undefined;
  const stage2PassCount = stage2Payload?.passed_cases;
  const stage2TotalCases = stage2Payload?.fixture_count;
  const stage2StmtCov = stage2Payload?.statement_coverage;
  const stage2ParaCov = stage2Payload?.paragraph_coverage;

  // Provenance comes from the audit event, never from the workspace toggle.
  const generatedCount = stage2Payload?.generated_fixture_count;
  const generatedOrigins = Array.isArray(stage2Payload?.generated_origins)
    ? stage2Payload.generated_origins.map((origin) =>
        origin === 'boundary' ? 'PIC boundary' : origin === 'gemini' ? 'Gemini' : String(origin),
      )
    : [];
  const stage2Provenance =
    typeof generatedCount !== 'number'
      ? 'Not recorded (older run)'
      : generatedCount === 0
        ? 'None, fixed inputs only'
        : `${generatedCount} used${
            generatedOrigins.length > 0 ? ` (${generatedOrigins.join(' and ')})` : ''
          }`;

  return (
    <div className="flex flex-col gap-4">
      <div role="note" className={`flex items-start gap-3 rounded-xl border p-4 ${bannerConfig.tone}`}>
        {bannerConfig.icon}
        <div className="space-y-1 text-xs">
          <p className="font-semibold">{bannerConfig.title}</p>
          <p className="leading-relaxed opacity-90">{bannerConfig.body}</p>
        </div>
      </div>

      {!stage2Payload && (
        <p className="rounded-xl border border-bone/15 bg-well px-3.5 py-3 text-xs text-sand">
          {audit
            ? 'This run has no Stage 2 record, so no characterization inputs, fixed or generated, were used.'
            : 'Stage 2 details appear once the audit trail has loaded.'}
        </p>
      )}

      {stage2Payload && (
        <div className="space-y-3 rounded-xl border border-bone/15 bg-panel p-4">
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-bone">
            Stage 2: how well the extracted rules predicted COBOL
          </h3>
          <FeatureStatusNote feature="stage2Predictions" />
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-bone/15 bg-well p-3.5">
            <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
              Predictions matching COBOL
            </div>
            <div className="mt-1 font-mono text-sm font-semibold text-bone">
              {String(stage2PassCount ?? 0)} of {String(stage2TotalCases ?? 0)} cases
            </div>
          </div>
          <div className="rounded-xl border border-bone/15 bg-well p-3.5">
            <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
              COBOL lines executed
            </div>
            <div className="mt-1 font-mono text-sm font-semibold text-emerald-200">
              {stage2StmtCov !== undefined ? `${(Number(stage2StmtCov) * 100).toFixed(1)}%` : 'N/A'} of statements,{' '}
              {stage2ParaCov !== undefined ? `${(Number(stage2ParaCov) * 100).toFixed(0)}%` : 'N/A'}{' '}
              of paragraphs
            </div>
          </div>
          <div className="rounded-xl border border-bone/15 bg-well p-3.5">
            <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
              Generated inputs
            </div>
            <div className="mt-1 font-mono text-sm font-semibold text-bone">{stage2Provenance}</div>
          </div>
        </div>
        </div>
      )}

      <h3 className="text-sm font-semibold text-bone">Java output compared with COBOL</h3>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-bone/15 bg-panel p-3.5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
            Observed Verdict Summary
          </div>
          <div className={`mt-1 font-mono text-sm font-semibold ${bannerConfig.statusColor}`}>
            {bannerConfig.statusLabel}
          </div>
        </div>
        <div className="rounded-xl border border-bone/15 bg-panel p-3.5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
            Repair Attempts
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-bone">
            {run.repair_attempts ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-bone/15 bg-panel p-3.5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
            Returned Parity Records
          </div>
          <div className="mt-1 font-mono text-sm font-semibold text-bone">
            {parityResults.length}
          </div>
        </div>
      </div>

      {parityResults.length === 0 ? (
        <EmptyState
          title="Stage 2 parity records pending"
          description="No ParityResult entries were returned for this run."
        />
      ) : (
        <ParityResultList
          results={parityResults}
          compareLegacyEnabled={compareLegacyEnabled}
          onJumpToSource={onJumpToSource}
        />
      )}

      {run.token_ledger && run.token_ledger.length > 0 && (
        <div className="rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md p-4">
          <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-phosphor">
            Token, time, and list-price-equivalent cost
          </h4>
          <div className="overflow-x-auto rounded-lg border border-bone/15 bg-well">
            <table className="w-full text-left font-mono text-xs">
              <thead className="border-b border-bone/15 bg-well text-[11px] uppercase text-ash">
                <tr>
                  <th className="px-3 py-2">Stage</th>
                  <th className="px-3 py-2">Model</th>
                  <th className="px-3 py-2">Total Tokens</th>
                  <th className="px-3 py-2">List-price cost (USD)</th>
                  <th className="px-3 py-2">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bone/10 text-bone">
                {run.token_ledger.map((entry, idx) => (
                  <tr key={`${entry.stage}-${idx}`}>
                    <td className="px-3 py-2 font-medium">{entry.stage}</td>
                    <td className="px-3 py-2 text-sand">{entry.model}</td>
                    <td className="px-3 py-2">{entry.total_tokens.toLocaleString('en-US')}</td>
                    <td className="px-3 py-2">${entry.estimated_cost_usd}</td>
                    <td className="px-3 py-2">{formatDuration(entry.latency_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export interface AuditTrailSectionProps {
  audit: AuditTrailResponse | null;
  auditPending: boolean;
  isExecuting: boolean;
  onRefreshAudit: () => void;
}

/**
 * Preserved SHA-256 Cryptographic Audit Log section in console styling.
 */
export function AuditTrailSection({
  audit,
  auditPending,
  isExecuting,
  onRefreshAudit,
}: AuditTrailSectionProps) {
  return (
    <section
      aria-label="SHA-256 Cryptographic Audit Log"
      className="flex flex-col gap-3 rounded-2xl border border-bone/15 bg-panel/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {audit?.verified ? (
            <ShieldCheck className="h-4 w-4 text-emerald-300" />
          ) : (
            <ShieldAlert className="h-4 w-4 text-amber-300" />
          )}
          <h4 className="text-sm font-semibold text-bone">SHA-256 audit chain</h4>
          {audit ? (
            <span
              className={`rounded-sm border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
                audit.verified
                  ? 'border-emerald-400/35 bg-ok-bg text-emerald-200'
                  : 'border-rose-300/40 bg-err-bg text-rose-200'
              }`}
            >
              {audit.verified ? 'Chain intact' : 'Chain check failed'}, {plural(audit.event_count, 'event')}
            </span>
          ) : (
            <span className="rounded-sm border border-bone/20 bg-well px-2.5 py-0.5 font-mono text-[11px] text-ash">
              {auditPending ? 'Pending audit events' : 'Not loaded'}
            </span>
          )}
        </div>
        <button
          type="button"
          disabled={isExecuting}
          onClick={onRefreshAudit}
          className="inline-flex items-center gap-1.5 rounded-lg border border-bone/25 bg-panel px-3 py-1.5 text-xs font-medium text-bone transition hover:bg-raised disabled:opacity-50"
        >
          <RefreshCw className="h-3 w-3" />
          Refresh Audit
        </button>
      </div>

      {audit ? (
        <div className="space-y-2.5">
          <div className="rounded-lg border border-bone/15 bg-well px-3 py-2 font-mono text-[11px] text-ash">
            head_hash: <span className="font-semibold text-bone">{audit.head_hash}</span>
            {audit.tamper_detail && (
              <span className="ml-2 font-semibold text-rose-200">({audit.tamper_detail})</span>
            )}
          </div>
          <div className="space-y-1.5">
            {audit.events.map((event, idx) => (
              <div
                key={`${event.event_hash}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-bone/15 bg-panel px-3 py-2 font-mono text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-ash">#{event.seq ?? idx}</span>
                  <span className="font-semibold text-phosphor">{event.event_type}</span>
                  {event.event_hash && (
                    <span className="text-[11px] text-ash">
                      {event.event_hash.slice(0, 14)}…
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-ash">{event.timestamp}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-xs text-sand">
          Audit chain events appear once execution completes (
          <code className="font-mono text-phosphor">GET /api/runs/{'{run_id}'}/audit</code>).
        </p>
      )}
    </section>
  );
}

interface ChangeUnitReviewCardProps {
  change: ChangeUnit;
  run: RunResponse;
  linkedRules: ExtractedRule[];
  audit: AuditTrailResponse | null;
  compareLegacyEnabled: boolean;
  reviewUiState?: PerChangeReviewUiState;
  disableActions: boolean;
  onJumpToSource: (target: SourceJumpTarget) => void;
  onSubmitReview: (changeId: string, payload: ChangeReviewRequest) => Promise<boolean>;
}

/**
 * Independent review card for a single ChangeUnit preserving dark Monaco Java editor,
 * Per-Change Risk Card, associated parity evidence, and Accept/Edit/Reject controls.
 */
function ChangeUnitReviewCard({
  change,
  run,
  linkedRules,
  audit,
  compareLegacyEnabled,
  reviewUiState,
  disableActions,
  onJumpToSource,
  onSubmitReview,
}: ChangeUnitReviewCardProps) {
  const [isEditingJava, setIsEditingJava] = useState(false);
  const [draftJavaCode, setDraftJavaCode] = useState(change.java_code);
  const [reason, setReason] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const localSubmittingRef = useRef(false);

  useEffect(() => {
    setDraftJavaCode(change.java_code);
    setIsEditingJava(false);
    setValidationError(null);
  }, [change.change_id, change.java_code]);

  const isSubmitting = Boolean(reviewUiState?.isSubmitting);
  const buttonsDisabled = isSubmitting || disableActions;

  const handleAction = async (action: ChangeReviewRequest['action']) => {
    if (localSubmittingRef.current || buttonsDisabled) {
      return;
    }
    setValidationError(null);

    if (action === 'accept' && !change.evidence_valid && !reason.trim()) {
      setValidationError(
        'Accepting a ChangeUnit when evidence_valid is false requires a non-empty typed reason.',
      );
      return;
    }

    if (action === 'edit') {
      const javaError = validateEditedJava(draftJavaCode, change.java_code);
      if (javaError) {
        setValidationError(javaError);
        return;
      }
    }

    localSubmittingRef.current = true;
    try {
      const ok = await onSubmitReview(change.change_id, {
        action,
        edited_code: action === 'edit' ? draftJavaCode : null,
        reason: reason.trim() ? reason.trim() : null,
      });

      if (ok) {
        setIsEditingJava(false);
        setReason('');
      }
    } finally {
      localSubmittingRef.current = false;
    }
  };

  const changeParity = change.parity_results ?? [];

  return (
    <article
      aria-label={`ChangeUnit ${change.change_id}`}
      className="flex flex-col gap-4 rounded-2xl border border-bone/15 bg-panel/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-bone/15 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <Code2 className="h-4 w-4 text-phosphor" />
          <span className="font-mono text-sm font-semibold text-bone">
            {change.change_id}
          </span>
          <span
            className={`rounded-sm border px-2.5 py-0.5 font-mono text-[11px] font-medium ${changeStateBadgeClasses(
              change.state,
            )}`}
          >
            state: {change.state}
          </span>
          <span
            className={`rounded-sm border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
              change.evidence_valid
                ? 'border-emerald-400/35 bg-ok-bg text-emerald-200'
                : 'border-amber-300/35 bg-warn-bg text-amber-200'
            }`}
          >
            evidence_valid: {String(change.evidence_valid)}
          </span>
        </div>

        <div className="flex items-center gap-2 font-mono text-[11px] text-ash">
          {change.updated_at && <span>updated: {change.updated_at}</span>}
        </div>
      </div>

      {isSubmitting && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-bone/30 bg-panel px-3 py-2 text-xs text-phosphor"
        >
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>
            {isEditingJava
              ? `Submitting edited Java code for ${change.change_id} and running sandbox re-verification…`
              : `Submitting review decision for ${change.change_id}…`}
          </span>
        </div>
      )}

      {reviewUiState?.success && !isSubmitting && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-400/35 bg-ok-bg px-3 py-2 text-xs text-emerald-100"
        >
          <span>
            Saved <strong>{reviewUiState.success.action}</strong> → state:{' '}
            <code className="font-mono font-semibold">{reviewUiState.success.state}</code> ·
            reverify_triggered:{' '}
            <code className="font-mono font-semibold">
              {String(reviewUiState.success.reverifyTriggered)}
            </code>
          </span>
          <span className="font-mono text-[11px] text-emerald-200">
            audit events: {reviewUiState.success.auditEventCount}
          </span>
        </div>
      )}

      {reviewUiState?.error && !isSubmitting && (
        <div
          role="alert"
          className="flex flex-col gap-1 rounded-lg border border-rose-300/40 bg-well px-3 py-2.5 text-xs text-rose-100"
        >
          <div className="flex flex-wrap items-center gap-2 font-mono">
            <span className="rounded border border-rose-300/35 bg-err-bg px-1.5 py-0.5 text-[10px] font-semibold text-rose-100">
              {reviewUiState.error.status && reviewUiState.error.status > 0
                ? `HTTP ${reviewUiState.error.status}`
                : 'NETWORK ERROR'}
            </span>
            <span className="font-semibold">{reviewUiState.error.code}</span>
            <span className="text-[11px] text-rose-200">
              retryable: {String(reviewUiState.error.retryable)} · attempt:{' '}
              {reviewUiState.error.attempt}
            </span>
          </div>
          <p>{reviewUiState.error.message}</p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="flex min-w-0 flex-col gap-3.5 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-bone/15 bg-panel px-3.5 py-2 text-xs">
            <div className="min-w-0 break-all font-mono font-medium text-bone">
              {change.java_package ? `${change.java_package}.` : ''}
              {change.java_class || 'JavaTranslation'}
            </div>
            <button
              type="button"
              disabled={buttonsDisabled}
              onClick={() => {
                setIsEditingJava((prev) => !prev);
                setDraftJavaCode(change.java_code);
                setValidationError(null);
              }}
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition disabled:opacity-50 ${
                isEditingJava
                  ? 'border-bone bg-bone font-semibold text-void'
                  : 'border-bone/25 bg-panel text-bone hover:bg-raised'
              }`}
            >
              <Edit3 className="h-3 w-3" />
              {isEditingJava ? 'Cancel Edit Mode' : 'Edit Java Code'}
            </button>
          </div>

          {isEditingJava && <FeatureStatusNote feature="fixtureDurability" />}

          <CodeEditor
            value={isEditingJava ? draftJavaCode : change.java_code}
            language="java"
            theme="vs-dark"
            height="360px"
            readOnly={!isEditingJava || buttonsDisabled}
            onChange={(nextValue) => setDraftJavaCode(nextValue ?? '')}
          />

          <RiskCard
            change={change}
            run={run}
            linkedRules={linkedRules}
            audit={audit}
            onJumpToSource={onJumpToSource}
          />

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-phosphor">
              Associated Parity Evidence ({changeParity.length})
            </div>
            <ParityResultList
              results={changeParity}
              compareLegacyEnabled={compareLegacyEnabled}
              onJumpToSource={onJumpToSource}
              compact
            />
          </div>
        </div>

        <aside className="flex flex-col gap-3.5 rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md p-4 lg:col-span-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-phosphor">
            Human Review Decision
          </div>

          <dl className="space-y-2 rounded-lg border border-bone/15 bg-well p-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <dt className="text-ash">Module</dt>
              <dd className="font-mono font-semibold text-bone">{change.module}</dd>
            </div>
            <div className="flex items-start justify-between gap-2">
              <dt className="text-ash">Rule IDs</dt>
              <dd className="text-right font-mono text-sand">
                {change.rule_ids && change.rule_ids.length > 0
                  ? change.rule_ids.join(', ')
                  : 'None'}
              </dd>
            </div>
            <div className="flex items-start justify-between gap-2">
              <dt className="text-ash">Legacy Lines</dt>
              <dd className="text-right font-mono text-sand">
                {formatLineRanges(change.legacy_lines)}
              </dd>
            </div>
            {change.review_reason && (
              <div className="flex items-start justify-between gap-2 border-t border-bone/10 pt-2">
                <dt className="text-ash">Last Reason</dt>
                <dd className="text-right text-bone">{change.review_reason}</dd>
              </div>
            )}
          </dl>

          {linkedRules.length > 0 && (
            <div className="space-y-1.5 rounded-lg border border-bone/15 bg-well p-3">
              <div className="font-mono text-[11px] uppercase tracking-wider text-ash">
                Referenced Rules ({linkedRules.length})
              </div>
              <ul className="space-y-1.5 text-xs text-sand">
                {linkedRules.map((rule) => (
                  <li key={rule.rule_id} className="leading-snug">
                    <span className="font-mono font-semibold text-phosphor">{rule.rule_id}</span>:{' '}
                    {rule.statement}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor={`review-reason-${change.change_id}`}
              className="text-xs font-medium text-bone"
            >
              Review Reason {!change.evidence_valid && '(Required for Accept)'}
            </label>
            <textarea
              id={`review-reason-${change.change_id}`}
              rows={3}
              disabled={buttonsDisabled}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Optional rationale (required if accepting with evidence_valid=false)"
              className="w-full rounded-lg border border-bone/25 bg-well px-3 py-2 text-xs text-bone placeholder:text-ash/70 focus:border-bone focus:outline-none disabled:opacity-50"
            />
          </div>

          {validationError && (
            <p className="rounded-lg border border-rose-300/35 bg-err-bg px-3 py-2 text-xs text-rose-100">
              {validationError}
            </p>
          )}

          <div className="mt-auto grid grid-cols-1 gap-2">
            <button
              type="button"
              disabled={buttonsDisabled}
              onClick={() => void handleAction('accept')}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-emerald-400/35 bg-ok-bg px-3 py-2 text-xs font-semibold text-emerald-100 shadow-sm transition hover:bg-ok-hover disabled:cursor-not-allowed disabled:opacity-50"
            >
              <ThumbsUp className="h-3.5 w-3.5" />
              {isSubmitting ? 'Submitting…' : 'Accept Change'}
            </button>
            <button
              type="button"
              disabled={buttonsDisabled || !isEditingJava}
              onClick={() => void handleAction('edit')}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-bone px-3 py-2 text-xs font-semibold text-void shadow-sm transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
            >
              <FileCheck2 className="h-3.5 w-3.5" />
              {isSubmitting && isEditingJava ? 'Re-verifying…' : 'Save Edit & Reverify'}
            </button>
            <button
              type="button"
              disabled={buttonsDisabled}
              onClick={() => void handleAction('reject')}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-rose-300/35 bg-err-bg px-3 py-2 text-xs font-medium text-rose-100 transition hover:bg-err-hover disabled:cursor-not-allowed disabled:opacity-50"
            >
              <ThumbsDown className="h-3.5 w-3.5" />
              {isSubmitting ? 'Submitting…' : 'Reject Change'}
            </button>
          </div>
        </aside>
      </div>
    </article>
  );
}

export interface Stage3TranslationPanelProps {
  run: RunResponse | null;
  rules: ExtractedRule[];
  changes: ChangeUnit[];
  audit: AuditTrailResponse | null;
  auditPending: boolean;
  compareLegacyEnabled: boolean;
  reviewStates: Record<string, PerChangeReviewUiState>;
  isRefreshing: boolean;
  isExecuting: boolean;
  showAuditSection?: boolean;
  onJumpToSource: (target: SourceJumpTarget) => void;
  onRefreshChanges: () => void;
  onRefreshAudit: () => void;
  onSubmitReview: (changeId: string, payload: ChangeReviewRequest) => Promise<boolean>;
}

/**
 * Stage 3 Per-Change Review Workspace displaying every ChangeUnit
 * independently with Risk Cards, change-list refresh, and optional audit log section.
 */
export function Stage3TranslationPanel({
  run,
  rules,
  changes,
  audit,
  auditPending,
  compareLegacyEnabled,
  reviewStates,
  isRefreshing,
  isExecuting,
  showAuditSection = true,
  onJumpToSource,
  onRefreshChanges,
  onRefreshAudit,
  onSubmitReview,
}: Stage3TranslationPanelProps) {
  const rulesById = useMemo(() => {
    const map = new Map<string, ExtractedRule>();
    for (const rule of rules) {
      map.set(rule.rule_id, rule);
    }
    return map;
  }, [rules]);

  if (!run) {
    return (
      <EmptyState
        title="Stage 3 pending — no run executed yet"
        description="Execute a verification run to inspect generated Java BigDecimal code and submit per-change reviews."
      />
    );
  }

  const stateCounts = changes.reduce<Record<string, number>>((acc, item) => {
    acc[item.state] = (acc[item.state] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold text-bone">
            Stage 3: Per-Change Review Workspace ({changes.length})
          </h3>
          <p className="text-xs text-sand">
            {changes.length === 0
              ? 'No ChangeUnits returned yet.'
              : Object.entries(stateCounts)
                  .map(([state, count]) => `${count} ${state}`)
                  .join(' · ')}
          </p>
        </div>

        <button
          type="button"
          disabled={isRefreshing || isExecuting}
          onClick={onRefreshChanges}
          className="inline-flex items-center gap-1.5 rounded-lg border border-bone/25 bg-panel px-3 py-1.5 text-xs font-medium text-bone transition hover:bg-raised disabled:opacity-50"
        >
          <RefreshCw className={`h-3 w-3 ${isRefreshing ? 'animate-spin' : ''}`} />
          Refresh Changes
        </button>
      </div>

      {changes.length === 0 ? (
        <EmptyState
          title="No Java ChangeUnits returned"
          description={`Run ${run.run_id} has no ChangeUnit outputs yet.`}
          action={
            <button
              type="button"
              disabled={isRefreshing || isExecuting}
              onClick={onRefreshChanges}
              className="inline-flex items-center gap-1.5 rounded-lg border border-bone/25 bg-panel px-3 py-1.5 text-xs font-medium text-bone transition hover:bg-raised disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
              Refresh Changes
            </button>
          }
        />
      ) : (
        <div className="space-y-4">
          {changes.map((change) => {
            const linkedRules = (change.rule_ids ?? [])
              .map((id) => rulesById.get(id))
              .filter((r): r is ExtractedRule => Boolean(r));
            return (
              <ChangeUnitReviewCard
                key={change.change_id}
                change={change}
                run={run}
                linkedRules={linkedRules}
                audit={audit}
                compareLegacyEnabled={compareLegacyEnabled}
                reviewUiState={reviewStates[change.change_id]}
                disableActions={isExecuting}
                onJumpToSource={onJumpToSource}
                onSubmitReview={onSubmitReview}
              />
            );
          })}
        </div>
      )}

      {showAuditSection && (
        <AuditTrailSection
          audit={audit}
          auditPending={auditPending}
          isExecuting={isExecuting}
          onRefreshAudit={onRefreshAudit}
        />
      )}
    </div>
  );
}
