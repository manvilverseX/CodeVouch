'use client';

import { ShieldCheck } from 'lucide-react';
import type { HealthResponse, RunResponse } from '@/lib/api-types';

export type WorkspaceView = 'overview' | 'workspace' | 'evidence' | 'analytics';

export interface TopNavHeaderProps {
  activeView: WorkspaceView;
  activeRun: RunResponse | null;
  health: HealthResponse | null;
  scrollY?: number;
  scrollProgress?: number;
  onNavigate: (view: WorkspaceView) => void;
}

const NAV_ITEMS: Array<{
  id: WorkspaceView;
  label: string;
}> = [
  { id: 'overview', label: 'Overview' },
  { id: 'workspace', label: 'Verification Workspace' },
  { id: 'evidence', label: 'Evidence & Audit' },
  { id: 'analytics', label: 'Benchmark Analytics' },
];

/**
 * Sticky Bordo navigation header (`#4A0D14/85` -> `#3B0910/95` compact on scroll)
 * with animated Cream underline indicators, 2px bottom scroll-progress bar,
 * Forest Green (`#0F3D3A`) pinging sandbox beacon, and Cream primary CTA.
 */
export function TopNavHeader({
  activeView,
  activeRun,
  health,
  scrollY = 0,
  scrollProgress = 0,
  onNavigate,
}: TopNavHeaderProps) {
  const isCompact = scrollY > 40;

  return (
    <header
      className={`sticky top-0 z-50 border-b border-[#F5DABF]/15 backdrop-blur-md transition-all duration-300 ${
        isCompact
          ? 'bg-[#3B0910]/95 py-2.5 shadow-lg shadow-black/30'
          : 'bg-[#4A0D14]/85 py-4'
      }`}
    >
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => onNavigate('overview')}
              className="flex items-center gap-2.5 text-left transition-opacity duration-200 hover:opacity-90"
            >
              <ShieldCheck className="h-5 w-5 shrink-0 text-[#F5DABF]" />
              <span className="text-base font-semibold tracking-tight text-[#F5DABF]">
                CodeVouch
              </span>
            </button>

            <span className="hidden rounded-full border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-0.5 text-[11px] font-medium text-[#F5DABF]/90 sm:inline-flex">
              COBOL → Java Verification
            </span>
          </div>

          <div className="flex items-center gap-2 lg:hidden">
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="rounded-lg bg-[#F5DABF] px-3 py-1.5 text-xs font-semibold text-[#4A0D14] transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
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
                className={`group relative pb-1.5 text-xs font-medium transition-all duration-200 ${
                  isActive
                    ? 'text-[#F5DABF]'
                    : 'text-[#F5DABF]/70 hover:text-[#F5DABF]'
                }`}
              >
                <span>{item.label}</span>
                <span
                  aria-hidden="true"
                  className={`absolute bottom-0 left-0 h-0.5 w-full origin-left bg-[#F5DABF] transition-transform duration-200 ${
                    isActive ? 'scale-x-100' : 'scale-x-0 group-hover:scale-x-100'
                  }`}
                />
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
              className="inline-flex items-center gap-1.5 rounded-full border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-1 font-mono text-[11px] font-medium text-[#F5DABF] transition-all duration-200 hover:bg-[#6C151E]"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-[#F5DABF]" />
              {activeRun.module} · {activeRun.status}
            </button>
          )}

          {health ? (
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/30 bg-[#0F3D3A] px-3 py-1 text-[11px] font-medium text-emerald-100">
              <span className="relative flex h-2 w-2 items-center justify-center">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
              </span>
              Sandbox Connected
            </span>
          ) : (
            <span
              title="Backend API not currently reachable on NEXT_PUBLIC_API_URL"
              className="inline-flex items-center gap-2 rounded-full border border-emerald-400/25 bg-[#0F3D3A] px-3 py-1 text-[11px] font-medium text-[#F5DABF]"
            >
              <span className="relative flex h-2 w-2 items-center justify-center">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/60 opacity-75" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-amber-300" />
              </span>
              Sandbox Standby
            </span>
          )}

          <button
            type="button"
            onClick={() => onNavigate('workspace')}
            className="rounded-lg bg-[#F5DABF] px-3.5 py-1.5 text-xs font-semibold text-[#4A0D14] shadow-sm transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
          >
            New Verification
          </button>
        </div>
      </div>

      {/* 2px Cream scroll-progress indicator */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 h-[2px] bg-[#F5DABF] transition-[width] duration-75"
        style={{ width: `${Math.min(100, Math.max(0, scrollProgress)).toFixed(2)}%` }}
      />
    </header>
  );
}

export default TopNavHeader;
