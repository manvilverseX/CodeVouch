'use client';

import { useEffect, useRef, useState } from 'react';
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
  { id: 'evidence', label: 'Evidence & Audit' },
  { id: 'analytics', label: 'Benchmark Analytics' },
];

/**
 * Sticky Bordo navigation header (`#4A0D14/85` -> `#3B0910/95` compact past 40px)
 * with GPU `scaleX` bottom scroll-progress bar updated inside requestAnimationFrame
 * so scrolling never triggers full-header React re-renders.
 */
export function TopNavHeader({
  activeView,
  activeRun,
  health,
  onNavigate,
}: TopNavHeaderProps) {
  const [isCompact, setIsCompact] = useState(false);
  const progressRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    let rafId: number | null = null;
    const syncScroll = () => {
      rafId = null;
      const y = window.scrollY;
      setIsCompact(y > 40);

      if (progressRef.current) {
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        const ratio = docHeight > 0 ? Math.min(1, Math.max(0, y / docHeight)) : 0;
        progressRef.current.style.transform = `scaleX(${ratio.toFixed(4)})`;
      }
    };

    const scheduleSync = () => {
      if (rafId === null) {
        rafId = window.requestAnimationFrame(syncScroll);
      }
    };

    syncScroll();
    window.addEventListener('scroll', scheduleSync, { passive: true });
    window.addEventListener('resize', scheduleSync, { passive: true });
    return () => {
      window.removeEventListener('scroll', scheduleSync);
      window.removeEventListener('resize', scheduleSync);
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
    };
  }, [activeView]);

  return (
    <header
      className={`sticky top-0 z-50 border-b border-[#F5DABF]/15 backdrop-blur-md transition-[padding,background-color,box-shadow] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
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
              className="rounded-lg bg-[#F5DABF] px-3 py-1.5 text-xs font-semibold text-[#4A0D14] transition-[transform,box-shadow] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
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
                className={`group relative pb-1.5 text-xs font-medium transition-colors duration-200 ${
                  isActive
                    ? 'text-[#F5DABF]'
                    : 'text-[#F5DABF]/70 hover:text-[#F5DABF]'
                }`}
              >
                <span>{item.label}</span>
                <span
                  aria-hidden="true"
                  className={`absolute bottom-0 left-0 h-0.5 w-full origin-left bg-[#F5DABF] transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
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
              className="inline-flex items-center gap-1.5 rounded-full border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-1 font-mono text-[11px] font-medium text-[#F5DABF] transition-colors duration-200 hover:bg-[#6C151E]"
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
            className="rounded-lg bg-[#F5DABF] px-3.5 py-1.5 text-xs font-semibold text-[#4A0D14] shadow-sm transition-[transform,box-shadow] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
          >
            New Verification
          </button>
        </div>
      </div>

      {/* 2px GPU-composited Cream scroll-progress indicator */}
      <div
        ref={progressRef}
        aria-hidden="true"
        style={{ transform: 'scaleX(0)', willChange: 'transform' }}
        className="pointer-events-none absolute bottom-0 left-0 h-[2px] w-full origin-left bg-[#F5DABF]"
      />
    </header>
  );
}

export default TopNavHeader;
