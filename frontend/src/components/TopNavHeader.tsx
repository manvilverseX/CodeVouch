'use client';

import { BarChart3, FileSearch, Info, LayoutDashboard, SquareTerminal } from 'lucide-react';
import GitHubMark from '@/components/GitHubMark';
import { PROJECT_INFO } from '@/data/project-info';
import type { HealthResponse, RunResponse } from '@/lib/api-types';

export type WorkspaceView = 'overview' | 'workspace' | 'evidence' | 'analytics' | 'about';

export interface TopNavHeaderProps {
  activeView: WorkspaceView;
  activeRun: RunResponse | null;
  health: HealthResponse | null;
  onNavigate: (view: WorkspaceView) => void;
}

const NAV_ITEMS: Array<{
  id: WorkspaceView;
  label: string;
  railLabel: string;
  icon: typeof LayoutDashboard;
}> = [
  { id: 'overview', label: 'Overview', railLabel: 'Overview', icon: LayoutDashboard },
  {
    id: 'workspace',
    label: 'Verification Workspace',
    railLabel: 'Workspace',
    icon: SquareTerminal,
  },
  { id: 'evidence', label: 'Evidence & Audit', railLabel: 'Evidence', icon: FileSearch },
  { id: 'analytics', label: 'Benchmark Analytics', railLabel: 'Benchmarks', icon: BarChart3 },
  { id: 'about', label: 'About & Team', railLabel: 'About', icon: Info },
];

/**
 * Console shell navigation: a fixed rail on wide screens and a scrolling tab row
 * below that. The top bar names the current view, the active run, and whether the
 * backend API answered. It does not claim anything about the sandboxes, because
 * `GET /api/health` does not check them.
 */
export function TopNavHeader({ activeView, activeRun, health, onNavigate }: TopNavHeaderProps) {
  const activeLabel = NAV_ITEMS.find((item) => item.id === activeView)?.label;

  return (
    <>
      <nav
        aria-label="Primary"
        className="fixed inset-y-0 left-0 z-50 hidden w-24 flex-col border-r border-bone/10 bg-void/90 lg:flex"
      >
        <button
          type="button"
          onClick={() => onNavigate('overview')}
          aria-label="CodeVouch overview"
          className="flex h-16 shrink-0 items-center justify-center border-b border-bone/10 font-display text-2xl font-bold text-bone transition-colors hover:text-phosphor"
        >
          CV
        </button>
        <ul className="flex flex-col py-3">
          {NAV_ITEMS.map(({ id, label, railLabel, icon: Icon }) => {
            const isActive = activeView === id;
            return (
              <li key={id}>
                <button
                  type="button"
                  onClick={() => onNavigate(id)}
                  aria-label={label}
                  aria-current={isActive ? 'page' : undefined}
                  className={`flex w-full flex-col items-center gap-1.5 border-l-2 py-3.5 text-[11px] font-medium transition-colors ${
                    isActive
                      ? 'border-phosphor bg-phosphor/10 text-phosphor'
                      : 'border-transparent text-ash hover:bg-panel hover:text-bone'
                  }`}
                >
                  <Icon aria-hidden="true" className="h-5 w-5" />
                  {railLabel}
                </button>
              </li>
            );
          })}
        </ul>
        <a
          href={PROJECT_INFO.repositoryUrl}
          target="_blank"
          rel="noreferrer"
          aria-label="CodeVouch on GitHub"
          className="mt-auto flex h-16 items-center justify-center border-t border-bone/10 text-ash transition-colors hover:bg-panel hover:text-bone"
        >
          <GitHubMark />
        </a>
      </nav>

      <header className="sticky top-0 z-40 border-b border-bone/10 bg-void/90 backdrop-blur-md lg:pl-24">
        <div className="flex min-h-16 flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 sm:px-6">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="font-display text-xl font-bold text-bone"
          >
            Code<span className="text-phosphor">Vouch</span>
          </button>
          <span className="hidden border-l border-bone/20 pl-4 text-sm text-ash sm:inline">
            {activeLabel}
          </span>

          <div className="ml-auto flex items-center gap-2.5">
            {activeRun && (
              <button
                type="button"
                onClick={() => onNavigate('evidence')}
                title="Open the evidence for this run"
                className="hidden items-center border border-bone/20 bg-panel px-2.5 py-1 font-mono text-[11px] text-bone transition-colors hover:bg-raised md:inline-flex"
              >
                {activeRun.module} · {activeRun.status}
              </button>
            )}
            <span
              role="status"
              title={
                health
                  ? 'GET /api/health answered. This does not check the COBOL or Java sandboxes.'
                  : 'GET /api/health has not answered.'
              }
              className={`inline-flex items-center gap-2 border px-2.5 py-1 text-[11px] font-medium ${
                health
                  ? 'border-phosphor/35 bg-ok-bg text-phosphor'
                  : 'border-sodium/45 bg-warn-bg text-sodium'
              }`}
            >
              <span
                aria-hidden="true"
                className={`h-1.5 w-1.5 rounded-full ${health ? 'bg-phosphor' : 'bg-sodium'}`}
              />
              {health ? 'API connected' : 'API not reachable'}
            </span>
          </div>
        </div>

        <nav
          aria-label="Primary, compact"
          className="flex gap-1 overflow-x-auto border-t border-bone/10 px-3 lg:hidden"
        >
          {NAV_ITEMS.map(({ id, label }) => {
            const isActive = activeView === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onNavigate(id)}
                aria-current={isActive ? 'page' : undefined}
                className={`shrink-0 whitespace-nowrap border-b-2 px-2.5 py-3 text-xs font-medium ${
                  isActive ? 'border-phosphor text-phosphor' : 'border-transparent text-ash'
                }`}
              >
                {label}
              </button>
            );
          })}
        </nav>
      </header>
    </>
  );
}

export default TopNavHeader;
