'use client';

import {
  BarChart3,
  ClipboardCheck,
  Compass,
  FlaskConical,
  ShieldCheck,
} from 'lucide-react';
import ApiEndpointBadge from '@/components/ApiEndpointBadge';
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
  icon: typeof Compass;
}> = [
  { id: 'overview', label: 'Overview', icon: Compass },
  { id: 'workspace', label: 'Verification Workspace', icon: FlaskConical },
  { id: 'evidence', label: 'Results & Evidence', icon: ClipboardCheck },
  { id: 'analytics', label: 'Benchmark Analytics', icon: BarChart3 },
];

/**
 * Clean enterprise navigation bar connecting the four CodeVouch views while
 * preserving active session state across transitions.
 */
export function TopNavHeader({
  activeView,
  activeRun,
  health,
  onNavigate,
}: TopNavHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="flex items-center gap-3 text-left transition hover:opacity-90"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5 text-teal-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-semibold tracking-tight text-slate-900">
                  CodeVouch
                </span>
                <span className="hidden rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 sm:inline-flex">
                  COBOL → Java Verification
                </span>
              </div>
              <p className="hidden text-xs text-slate-500 sm:block">
                Evidence-driven behavioural verification for legacy modernization
              </p>
            </div>
          </button>

          <div className="flex items-center gap-2 lg:hidden">
            <ApiEndpointBadge />
          </div>
        </div>

        <nav aria-label="Primary Navigation" className="flex flex-wrap items-center gap-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium transition ${
                  isActive
                    ? 'bg-slate-900 text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className={`h-3.5 w-3.5 ${isActive ? 'text-teal-300' : 'text-slate-400'}`} />
                <span>{item.label}</span>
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
              className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-1 font-mono text-[11px] font-medium text-blue-700 transition hover:bg-blue-100"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-blue-600" />
              {activeRun.module} · {activeRun.status}
            </button>
          )}
          {health && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Backend: {health.status}
            </span>
          )}
          <ApiEndpointBadge />
        </div>
      </div>
    </header>
  );
}

export default TopNavHeader;
