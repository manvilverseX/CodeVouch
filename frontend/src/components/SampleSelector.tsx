'use client';

import { useRef, type ChangeEvent } from 'react';
import { FileCode2, FileUp } from 'lucide-react';
import { MOCK_COBOL_SAMPLES } from '@/data/mock-samples';

export type SampleSelectionKind = 'VALENGN' | 'INTCALC' | 'CUSTOM' | null;

export interface SampleSelectorProps {
  selectedSampleId: SampleSelectionKind;
  selectedFilename: string | null;
  sourceKind: 'mock' | 'upload' | null;
  onSelectSample: (sampleId: 'VALENGN' | 'INTCALC') => void;
  onUploadFile: (filename: string, content: string) => void;
  onInvalidUpload?: (filename: string, reason: string) => void;
}

const PRESET_IDS: Array<'VALENGN' | 'INTCALC'> = ['VALENGN', 'INTCALC'];

/**
 * Sample selector for preset COBOL programs (VALENGN.cbl, INTCALC.cbl)
 * and local `.cbl` file upload, displaying the active filename.
 */
export function SampleSelector({
  selectedSampleId,
  selectedFilename,
  sourceKind,
  onSelectSample,
  onUploadFile,
  onInvalidUpload,
}: SampleSelectorProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.cbl')) {
      onInvalidUpload?.(
        file.name,
        `Unsupported file "${file.name}". Please upload a valid .cbl COBOL source file.`,
      );
      return;
    }

    try {
      const content = await file.text();
      onUploadFile(file.name, content);
    } catch {
      onInvalidUpload?.(
        file.name,
        `Unable to read "${file.name}". Ensure the file is UTF-8 or plain ASCII text.`,
      );
    }
  };

  return (
    <section
      aria-label="COBOL Source Selector"
      className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">COBOL Program Source</h2>
          <p className="text-xs text-slate-400">
            Choose a local mock sample or upload your own <span className="font-mono">.cbl</span> file
          </p>
        </div>

        <div className="inline-flex w-fit items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs">
          <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-slate-400">Selected:</span>
          <span className="font-mono font-medium text-slate-100">
            {selectedFilename ?? 'None'}
          </span>
          {sourceKind && (
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                sourceKind === 'upload'
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-sky-500/15 text-sky-300'
              }`}
            >
              {sourceKind === 'upload' ? 'Uploaded' : 'Local Mock'}
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {PRESET_IDS.map((sampleId) => {
          const sample = MOCK_COBOL_SAMPLES[sampleId];
          const isSelected = selectedSampleId === sampleId;

          return (
            <button
              key={sample.id}
              type="button"
              onClick={() => onSelectSample(sample.id)}
              aria-pressed={isSelected}
              className={`flex flex-col items-start gap-1 rounded-lg border p-3 text-left transition ${
                isSelected
                  ? 'border-sky-500/60 bg-sky-500/10 ring-1 ring-sky-500/30'
                  : 'border-slate-800 bg-slate-950/70 hover:border-slate-700 hover:bg-slate-950'
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span className="font-mono text-sm font-semibold text-slate-100">
                  {sample.filename}
                </span>
                <span className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-300">
                  Sample
                </span>
              </div>
              <span className="text-xs text-slate-400">{sample.subtitle}</span>
            </button>
          );
        })}

        <div className="flex flex-col justify-between gap-2 rounded-lg border border-dashed border-slate-700 bg-slate-950/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-slate-100">Upload .cbl file</span>
            {selectedSampleId === 'CUSTOM' && selectedFilename && (
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                Active
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400">
            Load a local COBOL program into the workspace editor.
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".cbl"
            onChange={handleFileChange}
            className="hidden"
            aria-label="Upload COBOL .cbl file"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50 hover:bg-slate-800 hover:text-white"
          >
            <FileUp className="h-3.5 w-3.5 text-sky-400" />
            Choose .cbl file
          </button>
        </div>
      </div>
    </section>
  );
}

export default SampleSelector;
