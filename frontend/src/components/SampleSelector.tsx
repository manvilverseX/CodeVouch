'use client';

import { FileCode2 } from 'lucide-react';
import { BUNDLED_COBOL_SAMPLES, type SampleModuleId } from '@/data/mock-samples';

export interface SampleSelectorProps {
  selectedModule: SampleModuleId;
  disabled?: boolean;
  onSelectModule: (moduleId: SampleModuleId) => void;
}

const PRESET_IDS: SampleModuleId[] = ['VALENGN', 'INTCALC'];

/**
 * Module selector for the supported bundled read-only COBOL sample programs
 * (`VALENGN.cbl` and `INTCALC.cbl`).
 */
export function SampleSelector({
  selectedModule,
  disabled = false,
  onSelectModule,
}: SampleSelectorProps) {
  const activeSample = BUNDLED_COBOL_SAMPLES[selectedModule];

  return (
    <section
      aria-label="COBOL Module Selector"
      className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">COBOL Program Module</h2>
          <p className="text-xs text-slate-400">
            Select a bundled read-only COBOL sample module to create and execute a live backend run
          </p>
        </div>

        <div className="inline-flex w-fit items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs">
          <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-slate-400">Module:</span>
          <span className="font-mono font-medium text-slate-100">{activeSample.filename}</span>
          <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
            Bundled · Read-Only
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {PRESET_IDS.map((sampleId) => {
          const sample = BUNDLED_COBOL_SAMPLES[sampleId];
          const isSelected = selectedModule === sampleId;

          return (
            <button
              key={sample.id}
              type="button"
              disabled={disabled}
              onClick={() => onSelectModule(sample.id)}
              aria-pressed={isSelected}
              className={`flex flex-col items-start gap-1.5 rounded-lg border p-3.5 text-left transition disabled:cursor-not-allowed disabled:opacity-60 ${
                isSelected
                  ? 'border-sky-500/60 bg-sky-500/10 ring-1 ring-sky-500/30'
                  : 'border-slate-800 bg-slate-950/70 hover:border-slate-700 hover:bg-slate-950'
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span className="font-mono text-sm font-semibold text-slate-100">
                  {sample.filename}
                </span>
                <span className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] font-mono text-slate-300">
                  {sample.id}
                </span>
              </div>
              <span className="text-xs text-slate-400">{sample.subtitle}</span>
              <span className="font-mono text-[11px] text-slate-500">
                Copybooks: {sample.copybooks.join(', ')}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

export default SampleSelector;
