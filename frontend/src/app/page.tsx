import { Code2, ShieldCheck } from 'lucide-react';
import CodeEditor from '@/components/CodeEditor';
import { getApiBaseUrl } from '@/lib/api-config';

const SAMPLE_COBOL_PREVIEW = `       IDENTIFICATION DIVISION.
       PROGRAM-ID. VALENGN.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-INPUT-AMT         PIC S9(7)V99 VALUE +1250.50.
       01 WS-TAX-RATE          PIC V9999    VALUE .0825.
       01 WS-TOTAL-AMT         PIC S9(7)V99 VALUE ZERO.
       PROCEDURE DIVISION.
           COMPUTE WS-TOTAL-AMT ROUNDED =
               WS-INPUT-AMT + (WS-INPUT-AMT * WS-TAX-RATE).
           DISPLAY "TOTAL=" WS-TOTAL-AMT.
           STOP RUN.`;

export default function HomePage() {
  const apiBaseUrl = getApiBaseUrl();

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col gap-6 px-6 py-10">
      <header className="flex flex-col gap-3 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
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
        <span className="inline-flex w-fit items-center rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-mono text-slate-300">
          API: {apiBaseUrl}
        </span>
      </header>

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <Code2 className="h-4 w-4 text-sky-400" />
            <span>Legacy COBOL Source Preview (VALENGN)</span>
          </div>
          <span className="text-xs text-slate-400">Monaco Editor · Client-mounted</span>
        </div>

        <CodeEditor
          value={SAMPLE_COBOL_PREVIEW}
          language="plaintext"
          height="360px"
          readOnly
        />
      </section>
    </main>
  );
}
