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
 * Burgundy-enterprise module selector for bundled read-only COBOL sample
 * programs (`VALENGN.cbl` and `INTCALC.cbl`).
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
      className="flex flex-col gap-4 rounded-2xl border border-slate-700 bg-slate-900/90 p-5 shadow-lg shadow-black/20"
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[#FFF9F2]">COBOL Program Module</h2>
          <p className="text-xs text-[#DFBDBA]">
            Select a bundled, read-only COBOL sample module to inspect or run through verification.
          </p>
        </div>

        <div className="inline-flex w-fit items-center gap-2 rounded-lg border border-[#F5DABF]/20 bg-[#3D0910] px-3 py-1.5 text-xs">
          <FileCode2 className="h-3.5 w-3.5 text-[#F5DABF]" />
          <span className="text-[#CFA69F]">Selected:</span>
          <span className="font-mono font-semibold text-[#FFF9F2]">{activeSample.filename}</span>
          <span className="rounded-full border border-emerald-400/30 bg-[#0F3D3A] px-2 py-0.5 text-[10px] font-medium text-emerald-200">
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
              className={`flex flex-col items-start gap-1.5 rounded-xl border p-4 text-left transition disabled:cursor-not-allowed disabled:opacity-60 ${
                isSelected
                  ? 'border-teal-400 bg-slate-800 ring-1 ring-teal-400/25'
                  : 'border-slate-700 bg-slate-950 hover:border-slate-500 hover:bg-slate-800'
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span className="font-mono text-sm font-semibold text-[#FFF9F2]">
                  {sample.filename}
                </span>
                <span
                  className={`rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                    isSelected
                      ? 'border-teal-300 bg-teal-300 text-slate-950'
                      : 'border-slate-700 bg-slate-900 text-slate-300'
                  }`}
                >
                  {sample.id}
                </span>
              </div>
              <span className="text-xs leading-relaxed text-[#E6C6BF]">{sample.subtitle}</span>
              <span className="font-mono text-[11px] text-[#C89D95]">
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
