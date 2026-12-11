'use client';

import { ShieldCheck } from 'lucide-react';
import type { HealthResponse, RunResponse } from '@/lib/api-types';

export type WorkspaceView = 'overview' | 'workspace' | 'evidence' | 'analytics';

export interface TopNavHeaderProps {
  activeView: WorkspaceView;
  activeRun: RunResponse | null;
  health: HealthResponse | null;
  onNavigate: (view: WorkspaceView) => void;
}

const NAV_ITEMS: Array<{
  id: WorkspaceView;
  label: string;
}> = [
  { id: 'overview', label: 'Overview' },
  { id: 'workspace', label: 'Verification Workspace' },
  { id: 'evidence', label: 'Results & Evidence' },
  { id: 'analytics', label: 'Benchmark Analytics' },
];

/**
 * Sticky burgundy-enterprise navigation header matching the CodeVouch design
 * system while preserving active run context across all four views.
 */
export function TopNavHeader({
  activeView,
  activeRun,
  health,
  onNavigate,
}: TopNavHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-[#F5E1C8]/15 bg-[#4B0E16]/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="flex items-center gap-2.5 text-left transition hover:opacity-90"
          >
            <ShieldCheck className="h-5 w-5 shrink-0 text-[#F5E1C8]" />
            <span className="text-base font-semibold tracking-tight text-[#FFF9F2]">
              CodeVouch
            </span>
          </button>

          <span className="hidden rounded-full border border-[#F5E1C8]/20 bg-[#5C151D] px-2.5 py-0.5 text-[11px] font-medium text-[#E7C6BF] sm:inline-flex">
            COBOL → Java Verification
          </span>

          <div className="flex items-center gap-2 lg:hidden">
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="rounded-lg bg-[#F5E1C8] px-3 py-1.5 text-xs font-semibold text-[#4A0D15] transition hover:bg-[#FBF0DF]"
            >
              New Verification
            </button>
          </div>
        </div>

        <nav aria-label="Primary Navigation" className="flex flex-wrap items-center gap-5">
          {NAV_ITEMS.map((item) => {
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`border-b-2 pb-1 text-xs font-medium transition ${
                  isActive
                    ? 'border-[#F5E1C8] text-[#FFF9F2]'
                    : 'border-transparent text-[#D6AEAA] hover:text-[#FFF9F2]'
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2.5 lg:flex">
          {activeRun && (
            <button
              type="button"
              onClick={() => onNavigate('evidence')}
              title="Jump to active run results"
              className="inline-flex items-center gap-1.5 rounded-full border border-[#F5E1C8]/25 bg-[#5E161E] px-2.5 py-1 font-mono text-[11px] font-medium text-[#F5E1C8] transition hover:bg-[#6E1A23]"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-[#F5E1C8]" />
              {activeRun.module} · {activeRun.status}
            </button>
          )}

          {health ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/35 bg-[#0D3B32] px-3 py-1 text-[11px] font-medium text-emerald-200">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              Sandbox Connected
            </span>
          ) : (
            <span
              title="Backend API not currently reachable on NEXT_PUBLIC_API_URL"
              className="inline-flex items-center gap-1.5 rounded-full border border-[#F5E1C8]/20 bg-[#3B0A10] px-3 py-1 text-[11px] font-medium text-[#DFBDBA]"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-amber-300" />
              Local Preview
            </span>
          )}

          <button
            type="button"
            onClick={() => onNavigate('workspace')}
            className="rounded-lg bg-[#F5E1C8] px-3.5 py-1.5 text-xs font-semibold text-[#4A0D15] shadow-sm transition hover:bg-[#FBF0DF]"
          >
            New Verification
          </button>
        </div>
      </div>
    </header>
  );
}

export default TopNavHeader;
