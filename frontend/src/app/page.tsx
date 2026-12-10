import { ShieldCheck } from 'lucide-react';
import CodeWorkspace from '@/components/CodeWorkspace';
import { getApiBaseUrl } from '@/lib/api-config';

export default function HomePage() {
  const apiBaseUrl = getApiBaseUrl();

  return (
    <main className="mx-auto flex min-h-screen max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10">
      <header className="flex flex-col gap-3 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
              CodeVouch — Verified AI Legacy Modernization
            </h1>
            <p className="text-sm text-slate-400">
              Evidence-driven COBOL analysis, characterization testing, and Java BigDecimal parity workspace
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex w-fit items-center rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-300">
            Mock Demo Mode
          </span>
          <span className="inline-flex w-fit items-center rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-mono text-slate-300">
            API: {apiBaseUrl}
          </span>
        </div>
      </header>

      <CodeWorkspace />
    </main>
  );
}
