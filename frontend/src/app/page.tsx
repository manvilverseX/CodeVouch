import { ShieldCheck } from 'lucide-react';
import ApiEndpointBadge from '@/components/ApiEndpointBadge';
import CodeWorkspace from '@/components/CodeWorkspace';

export default function HomePage() {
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
          <span className="inline-flex w-fit items-center rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
            Live Backend Mode
          </span>
          <ApiEndpointBadge />
        </div>
      </header>

      <CodeWorkspace />
    </main>
  );
}
